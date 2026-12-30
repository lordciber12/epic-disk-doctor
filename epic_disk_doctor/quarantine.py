# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Quarantine: items are MOVED (never deleted) with a journal to undo it.

Layout: <root>/<UTC timestamp>/quarantine.json plus the moved items.
There is intentionally no purge command; free the space by deleting the
quarantine folder yourself once you are sure.
"""
import json
import os

from . import fsutil

JOURNAL = "quarantine.json"


def quarantine_root(env, override=None):
    return override or os.path.join(env.state_dir, "quarantine")


def _read_journal(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("entries"), list) else None


def _write_journal(session_dir, data):
    fsutil.atomic_write_bytes(os.path.join(session_dir, JOURNAL),
                              (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def _unsafe_target(path, root, env):
    """Refuse obviously dangerous move sources."""
    ap = os.path.abspath(path)
    if os.path.dirname(ap) == ap:
        return "refusing a filesystem root"
    if os.path.realpath(ap) == os.path.realpath(env.home):
        return "refusing the home folder"
    rr = os.path.realpath(root)
    rp = os.path.realpath(ap)
    if rp == rr or rp.startswith(rr + os.sep) or rr.startswith(rp + os.sep):
        return "item and quarantine folder overlap"
    return None


def move_to_quarantine(env, findings, override=None):
    """Move each Finding's path into a new session. -> dict result."""
    root = quarantine_root(env, override)
    os.makedirs(root, exist_ok=True)
    stamp = fsutil.utc_stamp(env.utcnow())
    session = os.path.join(root, stamp)
    n = 2
    while os.path.exists(session):
        session = os.path.join(root, "%s-%d" % (stamp, n))
        n += 1
    os.makedirs(session)
    sid = os.path.basename(session)
    journal = {"tool": "epic-disk-doctor", "version": 1, "session": sid,
               "created_utc": env.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "entries": []}
    result = {"quarantine": session, "moved": [], "failed": []}
    for i, f in enumerate(findings, 1):
        why = _unsafe_target(f.path, root, env)
        if why or not os.path.lexists(f.path):
            result["failed"].append({"id": f.id, "path": f.path, "error": why or "no longer exists"})
            continue
        safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in os.path.basename(f.path.rstrip("/\\")))
        stored = "%03d_%s" % (i, safe or "item")
        try:
            fsutil.move_path(f.path, os.path.join(session, stored))
        except OSError as exc:
            result["failed"].append({"id": f.id, "path": f.path, "error": str(exc)})
            continue
        entry = {"id": "%s-%d" % (sid, i), "finding_id": f.id, "category": f.category,
                 "title": f.title, "original_path": f.path, "stored": stored,
                 "size_bytes": f.size_bytes, "status": "quarantined",
                 "moved_utc": env.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")}
        journal["entries"].append(entry)
        _write_journal(session, journal)
        result["moved"].append({"id": entry["id"], "path": f.path,
                                "dest": os.path.join(session, stored),
                                "size_bytes": f.size_bytes})
    if not journal["entries"]:
        _write_journal(session, journal)
    return result


def list_entries(env, override=None):
    """-> list of (session_dir, journal, entry)"""
    root = quarantine_root(env, override)
    out = []
    for e in sorted(fsutil.list_dir(root), key=lambda x: x.name):
        if not e.is_dir(follow_symlinks=False):
            continue
        j = _read_journal(os.path.join(e.path, JOURNAL))
        if j is None:
            continue
        for ent in j["entries"]:
            out.append((e.path, j, ent))
    return out


def restore(env, which, override=None):
    """Restore one entry id or 'all'. Never overwrites existing paths.
    -> dict with restored / refused / unknown"""
    result = {"restored": [], "refused": [], "unknown": None}
    entries = list_entries(env, override)
    chosen = [x for x in entries if which == "all" or x[2].get("id") == which]
    if which != "all" and not chosen:
        result["unknown"] = which
        return result
    for session, journal, ent in chosen:
        if ent.get("status") != "quarantined":
            continue
        stored = os.path.join(session, os.path.basename(ent["stored"]))
        orig = ent["original_path"]
        if not os.path.lexists(stored):
            result["refused"].append({"id": ent["id"], "why": "missing", "path": stored})
            continue
        if os.path.lexists(orig):
            result["refused"].append({"id": ent["id"], "why": "exists", "path": orig})
            continue
        try:
            fsutil.move_path(stored, orig)
        except OSError as exc:
            result["refused"].append({"id": ent["id"], "why": "error", "path": str(exc)})
            continue
        ent["status"] = "restored"
        result["restored"].append({"id": ent["id"], "original": orig})
        _write_journal(session, journal)
    return result
