# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Scanning: read launcher records, find moved games, orphans and caches.

Privacy rule: only an explicit allowlist of record files is ever opened
(*.item, LauncherInstalled.dat, installed.json). Everything else (sizes,
ages, .egstore manifest *names*) is learned from directory listings and
stat() only. Credential-like names are denied even if someone asks.
"""
import fnmatch
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, List, Optional, Tuple

from . import fsutil

GB = 1024 ** 3
LOG_MAX_AGE_DAYS = 30

# ---------------------------------------------------------------- allowlist
ALLOWED_RECORD_PATTERNS = ("*.item", "launcherinstalled.dat", "installed.json")
DENIED_PATTERNS = (
    "user.json", "gameusersettings.ini", "*token*", "*auth*", "*credential*",
    "*secret*", "*password*", "*cookie*", "login data*", "*.pem", "*.key",
    "*.pfx", "config.json", "*.sqlite", "*.ldb",
)


def is_denied(name):
    low = os.path.basename(name).lower()
    return any(fnmatch.fnmatch(low, p) for p in DENIED_PATTERNS)


def is_allowed_record_name(name):
    low = os.path.basename(name).lower()
    if is_denied(low):
        return False
    return any(fnmatch.fnmatch(low, p) for p in ALLOWED_RECORD_PATTERNS)


def read_record_bytes(path):
    """The ONLY function that opens launcher files for reading."""
    if not is_allowed_record_name(path):
        raise PermissionError("not an allowlisted record file: %s" % os.path.basename(path))
    with open(path, "rb") as handle:
        return handle.read()


def decode_text(raw):
    """-> (text, bom_bytes, codec). BOM is split off so it can be restored."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8"), b"\xef\xbb\xbf", "utf-8"
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le"), b"\xff\xfe", "utf-16-le"
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be"), b"\xfe\xff", "utf-16-be"
    return raw.decode("utf-8"), b"", "utf-8"


# ------------------------------------------------------------------ context
@dataclass
class Env:
    platform: str
    home: str
    state_dir: str
    programdata: Optional[str] = None
    localappdata: Optional[str] = None
    heroic_configs: List[str] = field(default_factory=list)
    library_roots: List[str] = field(default_factory=list)
    environ: Dict[str, str] = field(default_factory=dict)
    running_check: Optional[Callable[[str], bool]] = None
    now: Optional[Callable[[], datetime]] = None
    scan_drives: Optional[bool] = None  # default: only on real Windows

    @property
    def is_windows(self):
        return self.platform == "windows"

    def utcnow(self):
        return self.now() if self.now else datetime.now(timezone.utc)


def make_env(platform=None, home=None, state_dir=None, programdata=None,
             localappdata=None, heroic_configs=None, library_roots=None,
             environ=None, running_check=None, now=None, scan_drives=None):
    environ = dict(os.environ if environ is None else environ)
    if platform is None:
        platform = "windows" if sys.platform.startswith("win") else "linux"
    home = home or os.path.expanduser("~")
    state_dir = state_dir or os.path.join(home, ".epic-disk-doctor")
    if platform == "windows":
        programdata = programdata or environ.get("ProgramData") or "C:\\ProgramData"
        localappdata = localappdata or environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
    return Env(platform=platform, home=home, state_dir=state_dir,
               programdata=programdata, localappdata=localappdata,
               heroic_configs=list(heroic_configs or []),
               library_roots=list(library_roots or []), environ=environ,
               running_check=running_check, now=now, scan_drives=scan_drives)


def launcher_name(env):
    return "EpicGamesLauncher.exe" if env.is_windows else "heroic"


def launcher_running(env):
    """True if the launcher process is running. Unknown -> False."""
    if env.running_check is not None:
        return bool(env.running_check(env.platform))
    try:
        if env.is_windows:
            out = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq EpicGamesLauncher.exe", "/NH"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20)
            return b"epicgameslauncher.exe" in out.stdout.lower()
        out = subprocess.run(["pgrep", "-i", "-x", "heroic"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20)
        return out.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


# --------------------------------------------------------------------- model
@dataclass
class Record:
    kind: str                 # item | dat | heroic
    file: str
    app_name: str
    title: str
    install_location: str
    guid: str
    install_size: int
    path_key: tuple
    related: List[Tuple[tuple, str, str]] = field(default_factory=list)


@dataclass
class Finding:
    id: str
    category: str             # moved | missing | orphan | cache | info
    title: str
    path: str
    size_bytes: int
    cleanable: bool = False
    extra: Dict[str, object] = field(default_factory=dict)

    def to_dict(self):
        return {"id": self.id, "category": self.category, "title": self.title,
                "path": self.path, "size_bytes": self.size_bytes,
                "size_gb": round(self.size_bytes / GB, 3),
                "cleanable": self.cleanable, "extra": self.extra}


@dataclass
class Report:
    platform: str
    records: List[Record] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)
    warnings: List[Tuple[str, dict]] = field(default_factory=list)
    record_files: List[str] = field(default_factory=list)
    # record index -> unique found path (only for broken/moved records)
    moves: Dict[int, str] = field(default_factory=dict)
    roots: List[str] = field(default_factory=list)

    def to_dict(self):
        return {
            "tool": "epic-disk-doctor",
            "platform": self.platform,
            "records": len(self.records),
            "record_files": self.record_files,
            "roots_searched": self.roots,
            "total_gb": round(sum(f.size_bytes for f in self.findings) / GB, 3),
            "reclaimable_gb": round(sum(f.size_bytes for f in self.findings if f.cleanable) / GB, 3),
            "findings": [f.to_dict() for f in self.findings],
            "warnings": [{"key": k, "params": p} for k, p in self.warnings],
        }


def short_id(prefix, text):
    return "%s-%s" % (prefix, hashlib.sha1(text.encode("utf-8", "surrogateescape")).hexdigest()[:8])


# ---------------------------------------------------------------- path utils
def norm_key(path, windows):
    p = path.replace("\\", "/").rstrip("/")
    return p.lower() if windows else p


def path_style(old_value, new_path):
    """Render new_path using the separator style of old_value (only when the
    new path is a Windows path or we are on Windows)."""
    looks_windows = os.name == "nt" or re.match(r"^[A-Za-z]:", new_path) is not None
    if not looks_windows:
        return new_path
    if "\\" in old_value and "/" not in old_value:
        return new_path.replace("/", "\\")
    if "/" in old_value and "\\" not in old_value:
        return new_path.replace("\\", "/")
    return new_path


def is_inside(child, parent, windows):
    c, p = norm_key(child, windows), norm_key(parent, windows)
    return c == p or c.startswith(p + "/")


# ------------------------------------------------------------ record reading
def _as_int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _str(v):
    return v if isinstance(v, str) else ""


def parse_item(path, data):
    if not isinstance(data, dict) or not isinstance(data.get("InstallLocation"), str):
        return []
    related = []
    for name in ("ManifestLocation", "StagingLocation", "CompleteManifestPath", "PendingManifestPath"):
        if isinstance(data.get(name), str) and data[name]:
            related.append(((name,), name, data[name]))
    return [Record("item", path, _str(data.get("AppName")),
                   _str(data.get("DisplayName")) or _str(data.get("AppName")),
                   data["InstallLocation"], _str(data.get("InstallationGuid")),
                   _as_int(data.get("InstallSize")), ("InstallLocation",), related)]


def parse_dat(path, data):
    out = []
    lst = data.get("InstallationList") if isinstance(data, dict) else None
    if not isinstance(lst, list):
        return out
    for i, ent in enumerate(lst):
        if isinstance(ent, dict) and isinstance(ent.get("InstallLocation"), str):
            name = _str(ent.get("AppName"))
            out.append(Record("dat", path, name, name, ent["InstallLocation"],
                              _str(ent.get("InstallationGuid")), 0,
                              ("InstallationList", i, "InstallLocation")))
    return out


def parse_heroic(path, data):
    out = []
    if not isinstance(data, dict):
        return out
    for app, ent in data.items():
        if isinstance(ent, dict) and isinstance(ent.get("install_path"), str):
            out.append(Record("heroic", path, _str(ent.get("app_name")) or app,
                              _str(ent.get("title")) or app, ent["install_path"],
                              _str(ent.get("egl_guid")), _as_int(ent.get("install_size")),
                              (app, "install_path")))
    return out


def load_file(path, parser, report):
    try:
        raw = read_record_bytes(path)
        text = decode_text(raw)[0]
        data = json.loads(text)
        recs = parser(path, data)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        report.warnings.append(("warn.unreadable", {"path": path, "err": str(exc)}))
        return
    report.record_files.append(path)
    report.records.extend(recs)


def heroic_installed_files(env):
    """-> list of (installed.json path, heroic_root)"""
    if env.heroic_configs:
        cfgs = list(env.heroic_configs)
    else:
        xdg = env.environ.get("XDG_CONFIG_HOME") or os.path.join(env.home, ".config")
        cfgs = [os.path.join(xdg, "heroic"),
                os.path.join(env.home, ".config", "heroic"),
                os.path.join(env.home, ".var", "app", "com.heroicgameslauncher.hgl", "config", "heroic")]
    found, seen = [], set()
    for cfg in cfgs:
        cands = []
        if os.path.isfile(cfg):
            cands.append((cfg, os.path.dirname(cfg)))
            parts = os.path.abspath(cfg).split(os.sep)
            if len(parts) > 3 and parts[-2] == "legendary" and parts[-3] == "legendaryConfig":
                cands = [(cfg, os.sep.join(parts[:-3]) or os.sep)]
        else:
            for rel in (("legendaryConfig", "legendary", "installed.json"),
                        ("legendary", "installed.json"), ("installed.json",)):
                cands.append((os.path.join(cfg, *rel), cfg))
        for fpath, root in cands:
            real = os.path.realpath(fpath)
            if os.path.isfile(fpath) and real not in seen:
                seen.add(real)
                found.append((fpath, root))
                break
    return found


def read_records(env, report):
    heroic_roots = []
    if env.is_windows:
        mdir = os.path.join(env.programdata, "Epic", "EpicGamesLauncher", "Data", "Manifests")
        for entry in sorted(fsutil.list_dir(mdir), key=lambda e: e.name.lower()):
            if entry.name.lower().endswith(".item") and entry.is_file(follow_symlinks=False):
                load_file(entry.path, parse_item, report)
        dat = os.path.join(env.programdata, "Epic", "UnrealEngineLauncher", "LauncherInstalled.dat")
        if os.path.isfile(dat):
            load_file(dat, parse_dat, report)
        # LauncherInstalled.dat has no guid: borrow it from the .item of the same app
        guids = {r.app_name: r.guid for r in report.records if r.kind == "item" and r.guid}
        for r in report.records:
            if r.kind == "dat" and not r.guid:
                r.guid = guids.get(r.app_name, "")
    else:
        for fpath, root in heroic_installed_files(env):
            load_file(fpath, parse_heroic, report)
            heroic_roots.append(root)
    return heroic_roots


# ---------------------------------------------------------------- game dirs
def default_roots(env):
    roots = []
    if env.is_windows:
        drives = env.scan_drives if env.scan_drives is not None else (os.name == "nt")
        if drives:
            for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
                base = letter + ":\\"
                if not os.path.isdir(base):
                    continue
                for rel in ("Epic Games", "Program Files\\Epic Games", "Games",
                            "Games\\Epic Games", "Games\\Epic"):
                    roots.append(base + rel)
    else:
        roots += [os.path.join(env.home, "Games", "Heroic"), os.path.join(env.home, "Games")]
        for pattern in ("/mnt/*/Games/Heroic", "/mnt/*/Games", "/mnt/*/Heroic",
                        "/run/media/*/*/Games", "/run/media/*/*/Games/Heroic",
                        "/media/*/*/Games", "/media/*/*/Games/Heroic"):
            roots += sorted(glob.glob(pattern))
    return roots


def _egstore_guids(d):
    es = os.path.join(d, ".egstore")
    if not fsutil.is_real_dir(es):
        return None
    guids = set()
    for e in fsutil.list_dir(es):
        if e.name.lower().endswith(".manifest"):
            guids.add(e.name[:-9].lower())
    return guids


def find_game_dirs(root, max_depth=2):
    """Folders containing .egstore within max_depth below root (or root itself).
    -> list of (path, set_of_lowercase_guids). Listing only; no file is opened."""
    g = _egstore_guids(root)
    if g is not None:
        return [(root, g)]
    out = []
    level = [root]
    for _depth in range(max_depth):
        nxt = []
        for d in level:
            for e in sorted(fsutil.list_dir(d), key=lambda x: x.name):
                try:
                    if not e.is_dir(follow_symlinks=False) or e.is_symlink():
                        continue
                except OSError:
                    continue
                g = _egstore_guids(e.path)
                if g is not None:
                    out.append((e.path, g))
                else:
                    nxt.append(e.path)
        level = nxt
    return out


def collect_roots(env, records):
    windows = env.is_windows
    roots, seen = [], set()

    def add(p):
        if not p or not os.path.isdir(p):
            return
        k = norm_key(os.path.realpath(p), windows)
        if k not in seen:
            seen.add(k)
            roots.append(p)

    for p in env.library_roots:
        add(p)
    for p in default_roots(env):
        add(p)
    home = norm_key(os.path.realpath(env.home), windows)
    for r in records:
        if os.path.isdir(r.install_location):
            parent = os.path.dirname(r.install_location.rstrip("/\\"))
            if not parent or os.path.dirname(parent) == parent:
                continue  # filesystem root: too broad
            if norm_key(os.path.realpath(parent), windows) == home:
                continue
            add(parent)
    return roots


# -------------------------------------------------------------------- caches
def _heroic_cache_items(env, heroic_roots):
    items = []
    names = ("Cache", "Code Cache", "GPUCache", "DawnCache", "GrShaderCache", "ShaderCache")
    cutoff = env.utcnow() - timedelta(days=LOG_MAX_AGE_DAYS)
    for root in heroic_roots:
        for n in names:
            p = os.path.join(root, n)
            if fsutil.is_real_dir(p):
                items.append(("Heroic cache: " + n, p))
        stack = [os.path.join(root, "logs")]
        while stack:
            d = stack.pop()
            for e in fsutil.list_dir(d):
                try:
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                if fsutil.is_link_like(st):
                    continue
                if e.is_dir(follow_symlinks=False):
                    stack.append(e.path)
                elif datetime.fromtimestamp(st.st_mtime, timezone.utc) < cutoff:
                    items.append(("Heroic log >%dd: %s" % (LOG_MAX_AGE_DAYS, e.name), e.path))
    for p in (os.path.join(env.home, ".cache", "heroic"),
              os.path.join(env.home, ".var", "app", "com.heroicgameslauncher.hgl", "cache")):
        if fsutil.is_real_dir(p):
            items.append(("Heroic cache dir", p))
    return items


def _windows_cache_items(env):
    items = []
    saved = os.path.join(env.localappdata, "EpicGamesLauncher", "Saved")
    for e in sorted(fsutil.list_dir(saved), key=lambda x: x.name):
        low = e.name.lower()
        if e.is_dir(follow_symlinks=False) and not e.is_symlink():
            if low.startswith("webcache"):
                items.append(("Launcher web cache: " + e.name, e.path))
            elif low in ("logs", "crashes"):
                items.append(("Launcher " + low, e.path))
    return items


def _wine_prefixes(env, heroic_roots):
    out = []
    bases = [os.path.join(env.home, "Games", "Heroic", "Prefixes", "default")]
    for r in heroic_roots:
        bases.append(os.path.join(r, "Prefixes"))
    for base in bases:
        for e in sorted(fsutil.list_dir(base), key=lambda x: x.name):
            if e.is_dir(follow_symlinks=False) and not e.is_symlink():
                out.append(("Wine prefix: " + e.name, e.path))
    return out


# ---------------------------------------------------------------------- scan
def scan(env):
    report = Report(platform=env.platform)
    heroic_roots = read_records(env, report)
    windows = env.is_windows
    if not report.records and not report.record_files:
        report.warnings.append(("warn.no_records", {}))

    roots = collect_roots(env, report.records)
    report.roots = roots
    game_dirs = []          # (path, guids)
    seen_dirs = set()
    for root in roots:
        for path, guids in find_game_dirs(root):
            k = norm_key(os.path.realpath(path), windows)
            if k not in seen_dirs:
                seen_dirs.add(k)
                game_dirs.append((path, guids))
    by_guid = {}
    for path, guids in game_dirs:
        for g in guids:
            by_guid.setdefault(g, []).append(path)

    # broken records -> moved / missing (one finding per game, even if the
    # game is recorded in several files)
    grouped = {}
    for idx, rec in enumerate(report.records):
        if os.path.isdir(rec.install_location):
            continue
        cands = sorted(set(by_guid.get(rec.guid.lower(), []))) if rec.guid else []
        if len(cands) == 1:
            report.moves[idx] = cands[0]
            gkey = ("moved", rec.app_name or rec.title, norm_key(cands[0], windows))
        else:
            gkey = ("missing", rec.app_name or rec.title, norm_key(rec.install_location, windows))
        if gkey in grouped:
            grouped[gkey].extra["record_files"].append(rec.file)
            continue
        extra = {"app_name": rec.app_name, "kind": rec.kind, "old_path": rec.install_location,
                 "record_files": [rec.file]}
        fid = short_id(gkey[0], repr(gkey))
        if len(cands) == 1:
            extra["found_path"] = cands[0]
            f = Finding(fid, "moved", rec.title, cands[0], fsutil.path_size(cands[0]), False, extra)
        else:
            if len(cands) > 1:
                extra.update(candidates=cands, ambiguous=True)
            f = Finding(fid, "missing", rec.title, rec.install_location, rec.install_size, False, extra)
        grouped[gkey] = f
        report.findings.append(f)

    # orphans: .egstore folders not referenced by any record
    rec_guids = {r.guid.lower() for r in report.records if r.guid}
    moved_targets = {norm_key(p, windows) for p in report.moves.values()}
    orphan_dirs, referenced_dirs = [], []
    for path, guids in game_dirs:
        ref = (norm_key(path, windows) in moved_targets
               or is_referenced(path, report, windows)
               or bool(guids & rec_guids))
        (referenced_dirs if ref else orphan_dirs).append(path)
    for path in orphan_dirs:
        report.findings.append(Finding(
            short_id("orphan", norm_key(path, windows)), "orphan",
            os.path.basename(path.rstrip("/\\")), path, fsutil.path_size(path), True, {}))

    # caches
    cache_items = _windows_cache_items(env) if windows else _heroic_cache_items(env, heroic_roots)
    for path in referenced_dirs + [r.install_location for r in report.records
                                   if os.path.isdir(r.install_location)]:
        bps = os.path.join(path, ".egstore", "bps")
        if fsutil.is_real_dir(bps):
            cache_items.append(("Partial download leftovers (bps): "
                                + os.path.basename(path.rstrip("/\\")), bps))
    seen = set()
    for title, path in cache_items:
        k = norm_key(os.path.realpath(path), windows)
        if k in seen:
            continue
        seen.add(k)
        report.findings.append(Finding(short_id("cache", norm_key(path, windows)),
                                       "cache", title, path, fsutil.path_size(path), True, {}))
    if not windows:
        for title, path in _wine_prefixes(env, heroic_roots):
            report.findings.append(Finding(short_id("info", norm_key(path, windows)),
                                           "info", title, path, fsutil.path_size(path), False, {}))

    report.findings.sort(key=lambda f: (-f.size_bytes, f.category, f.path))
    return report


def is_referenced(path, report, windows):
    """True if any install record points at / inside / above path."""
    return any(is_inside(path, r.install_location, windows) or
               is_inside(r.install_location, path, windows) for r in report.records)
