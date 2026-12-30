# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Repair install records (dry-run by default), back up first, and restore.

Only path-valued fields are rewritten, by splicing the new string into the
original text, so BOM, line endings, key order and whitespace are preserved.
"""
import hashlib
import json
import os
import shutil
from dataclasses import dataclass
from typing import Dict, List, Tuple

from . import core, fsutil, jsonedit

BACKUP_DIRNAME = "backups"


@dataclass
class Edit:
    file: str
    app_name: str
    field: str
    jsonpath: tuple
    old: str
    new: str

    def to_dict(self):
        return {"file": self.file, "app_name": self.app_name, "field": self.field,
                "old": self.old, "new": self.new}


def _rebase(value, old_loc, new_loc_found, windows):
    """If value lies under old_loc, return it re-rooted at the new location
    (keeping the separator style of value). Otherwise None."""
    if not core.is_inside(value, old_loc, windows):
        return None
    prefix_len = len(old_loc.rstrip("/\\"))
    remainder = value[prefix_len:]
    base = core.path_style(value, new_loc_found)
    return base.rstrip("/\\") + remainder


def plan_repairs(report, env):
    """Edits needed to point every moved record at its found folder."""
    windows = env.is_windows
    edits = []  # type: List[Edit]
    for idx, found in sorted(report.moves.items()):
        rec = report.records[idx]
        new_loc = core.path_style(rec.install_location, found)
        if new_loc != rec.install_location:
            edits.append(Edit(rec.file, rec.app_name, rec.path_key[-1], rec.path_key,
                              rec.install_location, new_loc))
        for jpath, name, value in rec.related:
            new_val = _rebase(value, rec.install_location, found, windows)
            if new_val is not None and new_val != value:
                edits.append(Edit(rec.file, rec.app_name, name, jpath, value, new_val))
    return edits


def apply_edits_to_bytes(raw, edits):
    """-> new raw bytes with only the given string fields replaced."""
    text, bom, codec = core.decode_text(raw)
    original = json.loads(text)
    repl = {e.jsonpath: e.new for e in edits}
    new_text = jsonedit.replace_strings(text, repl)
    # sanity: parsed result must equal original with only those fields changed
    expected = json.loads(text)
    for path, value in repl.items():
        node = expected
        for part in path[:-1]:
            node = node[part]
        node[path[-1]] = value
    if json.loads(new_text) != expected or json.loads(text) != original:
        raise ValueError("internal check failed: unexpected change")
    return bom + new_text.encode(codec)


# ------------------------------------------------------------------- backup
def backups_root(env):
    return os.path.join(env.state_dir, BACKUP_DIRNAME)


def _unique_dir(parent, name):
    path = os.path.join(parent, name)
    n = 2
    while os.path.exists(path):
        path = os.path.join(parent, "%s-%d" % (name, n))
        n += 1
    os.makedirs(path)
    return path


def create_backup(env, files):
    """Copy every record file into a fresh timestamped dir + manifest.json."""
    root = backups_root(env)
    os.makedirs(root, exist_ok=True)
    bdir = _unique_dir(root, fsutil.utc_stamp(env.utcnow()))
    entries = []
    for i, src in enumerate(files, 1):
        data = core.read_record_bytes(src)
        name = "%04d_%s" % (i, os.path.basename(src))
        fsutil.atomic_write_bytes_new(os.path.join(bdir, name), data)
        entries.append({"backup_name": name, "original_path": src,
                        "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    manifest = {"tool": "epic-disk-doctor", "version": 1,
                "created_utc": env.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "platform": env.platform, "files": entries}
    fsutil.atomic_write_bytes_new(os.path.join(bdir, "manifest.json"),
                                  (json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
    return bdir


def run_repair(env, report, apply):
    """-> dict result. Caller handles the running-launcher refusal."""
    edits = plan_repairs(report, env)
    result = {"apply": apply, "edits": [e.to_dict() for e in edits],
              "backup": None, "updated": [], "failed": []}
    if not apply or not edits:
        return result
    result["backup"] = create_backup(env, list(report.record_files))
    by_file = {}  # type: Dict[str, List[Edit]]
    for e in edits:
        by_file.setdefault(e.file, []).append(e)
    for path, file_edits in by_file.items():
        try:
            raw = core.read_record_bytes(path)
            fsutil.atomic_write_bytes(path, apply_edits_to_bytes(raw, file_edits))
            result["updated"].append(path)
        except (OSError, ValueError, KeyError) as exc:
            result["failed"].append({"file": path, "error": str(exc)})
    return result


# ------------------------------------------------------------------ restore
def find_backup(env, spec):
    """spec: a directory path or 'latest'. -> dir or None."""
    if spec == "latest":
        root = backups_root(env)
        names = sorted(e.name for e in fsutil.list_dir(root)
                       if e.is_dir() and os.path.isfile(os.path.join(e.path, "manifest.json")))
        return os.path.join(root, names[-1]) if names else None
    return spec if os.path.isfile(os.path.join(spec, "manifest.json")) else None


def run_restore(env, bdir, apply):
    """-> dict with 'items' (planned) and 'restored' / 'skipped'."""
    with open(os.path.join(bdir, "manifest.json"), "r", encoding="utf-8") as fh:
        manifest = json.load(fh)
    result = {"backup": bdir, "apply": apply, "items": [], "restored": [], "skipped": []}
    for ent in manifest.get("files", []):
        name = ent.get("backup_name", "")
        orig = ent.get("original_path", "")
        src = os.path.join(bdir, os.path.basename(name))
        if not core.is_allowed_record_name(orig):
            result["skipped"].append({"name": name, "why": "original is not an allowlisted record file"})
            continue
        try:
            with open(src, "rb") as fh:
                data = fh.read()
        except OSError as exc:
            result["skipped"].append({"name": name, "why": str(exc)})
            continue
        if hashlib.sha256(data).hexdigest() != ent.get("sha256"):
            result["skipped"].append({"name": name, "why": "checksum mismatch"})
            continue
        result["items"].append({"original": orig, "backup": src})
        if apply:
            try:
                fsutil.atomic_write_bytes(orig, data)
                result["restored"].append(orig)
            except OSError as exc:
                result["skipped"].append({"name": name, "why": str(exc)})
    return result
