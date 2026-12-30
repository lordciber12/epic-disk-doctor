# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Command line interface. Exit codes: 0 ok, 1 error/partial failure,
2 refused (launcher running, bad selection)."""
import argparse
import json
import os
import sys

from . import __version__, core, i18n, quarantine, repair
from .i18n import t


def _gb(n):
    return "%.2f" % (n / core.GB)


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--platform", choices=("windows", "linux"), help="override OS detection")
    common.add_argument("--programdata", help="Windows: ProgramData folder")
    common.add_argument("--localappdata", help="Windows: LocalAppData folder")
    common.add_argument("--heroic-config", action="append", default=[],
                        help="Heroic config dir or installed.json (repeatable)")
    common.add_argument("--library-root", action="append", default=[],
                        help="extra folder where games may live (repeatable)")
    common.add_argument("--state-dir", help="backups/quarantine location (default ~/.epic-disk-doctor)")
    common.add_argument("--home", help="home folder override (mainly for tests)")
    common.add_argument("--lang", choices=i18n.LANGS, help="es or en")
    common.add_argument("--json", action="store_true", help="machine-readable output")

    p = argparse.ArgumentParser(prog="epic-disk-doctor",
                                description="Find Epic/Heroic games that would re-download, repair "
                                            "install records, report cache/orphan space.")
    p.add_argument("--version", action="version", version="epic-disk-doctor " + __version__)
    sub = p.add_subparsers(dest="command")
    sub.required = True

    sub.add_parser("scan", parents=[common], help="read-only report")

    r = sub.add_parser("repair", parents=[common], help="fix records of moved games (dry-run by default)")
    r.add_argument("--apply", action="store_true", help="really write (after a backup)")
    r.add_argument("--force", action="store_true", help="ignore the launcher-running check")

    rs = sub.add_parser("restore", parents=[common], help="restore record files from a backup")
    rs.add_argument("--backup", required=True, help="backup directory or 'latest'")
    rs.add_argument("--apply", action="store_true")
    rs.add_argument("--force", action="store_true")

    c = sub.add_parser("clean", parents=[common], help="move caches/orphans to quarantine (dry-run by default)")
    c.add_argument("--apply", action="store_true", help="really MOVE items to quarantine")
    c.add_argument("--force", action="store_true", help="ignore the launcher-running check (caches only)")
    c.add_argument("--only", choices=("caches", "orphans", "all"), default="caches")
    c.add_argument("--item", action="append", default=[], help="only this item ID (repeatable)")
    c.add_argument("--quarantine", help="quarantine folder (default <state-dir>/quarantine)")

    sub.add_parser("gui", parents=[common], help="open the graphical interface (needs tkinter)")

    q = sub.add_parser("quarantine", help="inspect or undo quarantined items")
    qs = q.add_subparsers(dest="qcommand")
    qs.required = True
    ql = qs.add_parser("list", parents=[common], help="list quarantined items")
    ql.add_argument("--quarantine", help="quarantine folder")
    qr = qs.add_parser("restore", parents=[common], help="move items back (never overwrites)")
    qr.add_argument("id", help="entry id or 'all'")
    qr.add_argument("--quarantine", help="quarantine folder")
    return p


def env_from_args(a):
    return core.make_env(platform=a.platform, home=a.home, state_dir=a.state_dir,
                         programdata=a.programdata, localappdata=a.localappdata,
                         heroic_configs=a.heroic_config, library_roots=a.library_root)


def emit(a, payload):
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def describe(f, lang):
    x = f.extra
    gb = _gb(f.size_bytes)
    if f.category == "moved":
        return t(lang, "detail.moved", title=f.title, found=f.path, gb=gb)
    if f.category == "missing":
        if x.get("ambiguous"):
            return t(lang, "detail.moved_ambiguous", title=f.title, n=len(x.get("candidates", [])))
        return t(lang, "detail.missing", title=f.title, path=f.path)
    if f.category == "orphan":
        return t(lang, "detail.orphan", path=f.path)
    if f.category == "info":
        return t(lang, "detail.info", path=f.path)
    return "%s - %s" % (f.title, f.path)


def render_table(findings, lang):
    rows = [(f.id, t(lang, "type." + f.category), _gb(f.size_bytes), describe(f, lang)) for f in findings]
    head = (t(lang, "col.id"), t(lang, "col.type"), t(lang, "col.gb"), t(lang, "col.detail"))
    w = [max(len(head[i]), *(len(r[i]) for r in rows)) if rows else len(head[i]) for i in range(3)]
    lines = ["  ".join([head[0].ljust(w[0]), head[1].ljust(w[1]), head[2].rjust(w[2]), head[3]])]
    for r in rows:
        lines.append("  ".join([r[0].ljust(w[0]), r[1].ljust(w[1]), r[2].rjust(w[2]), r[3]]))
    return "\n".join(lines)


def _warnings(report, lang):
    for key, params in report.warnings:
        print(t(lang, "warn.prefix", msg=t(lang, key, **params)), file=sys.stderr)


def cmd_scan(a, env, lang):
    report = core.scan(env)
    if a.json:
        emit(a, report.to_dict())
        return 0
    print(t(lang, "scan.title", platform=env.platform))
    print(t(lang, "scan.records", n=len(report.records)))
    _warnings(report, lang)
    if not report.findings:
        print(t(lang, "scan.none"))
        return 0
    print(render_table(report.findings, lang))
    total = sum(f.size_bytes for f in report.findings if f.cleanable)
    print(t(lang, "scan.summary", n=len(report.findings), gb=_gb(total)))
    return 0


def cmd_repair(a, env, lang):
    report = core.scan(env)
    running = a.apply and not a.force and core.launcher_running(env)
    if running:
        if a.json:
            emit(a, {"refused": "launcher_running", "launcher": core.launcher_name(env)})
        else:
            print(t(lang, "repair.running", name=core.launcher_name(env)), file=sys.stderr)
        return 2
    result = repair.run_repair(env, report, a.apply)
    if a.json:
        emit(a, result)
        return 1 if result["failed"] else 0
    print(t(lang, "repair.title", mode=t(lang, "mode.apply" if a.apply else "mode.dry")))
    _warnings(report, lang)
    if not result["edits"]:
        print(t(lang, "repair.nothing"))
        return 0
    for e in result["edits"]:
        print(t(lang, "repair.diff", file=e["file"], field=e["field"],
                old=json.dumps(e["old"]), new=json.dumps(e["new"])))
    if not a.apply:
        print(t(lang, "repair.dry"))
        return 0
    print(t(lang, "repair.backup", path=result["backup"]))
    for p in result["updated"]:
        print(t(lang, "repair.written", file=p))
    for fl in result["failed"]:
        print(t(lang, "repair.failed", file=fl["file"], err=fl["error"]), file=sys.stderr)
    if not result["failed"]:
        print(t(lang, "repair.done", n=len(result["updated"]), path=result["backup"]))
    return 1 if result["failed"] else 0


def cmd_restore(a, env, lang):
    bdir = repair.find_backup(env, a.backup)
    if not bdir:
        print(t(lang, "restore.no_backup", what=a.backup), file=sys.stderr)
        return 1
    if a.apply and not a.force and core.launcher_running(env):
        print(t(lang, "repair.running", name=core.launcher_name(env)), file=sys.stderr)
        return 2
    result = repair.run_restore(env, bdir, a.apply)
    if a.json:
        emit(a, result)
        return 0 if not result["skipped"] else 1
    print(t(lang, "restore.title", mode=t(lang, "mode.apply" if a.apply else "mode.dry")))
    for it in result["items"]:
        print(t(lang, "restore.item", original=it["original"], backup=it["backup"]))
    for s in result["skipped"]:
        print(t(lang, "restore.bad", name=s["name"], why=s["why"]), file=sys.stderr)
    if a.apply:
        print(t(lang, "restore.done", n=len(result["restored"])))
    else:
        print(t(lang, "restore.dry"))
    return 1 if result["skipped"] else 0


def select_clean(report, only, items, windows):
    """-> (selected cleanable findings, unknown ids). Nested items dropped."""
    by_id = {f.id: f for f in report.findings if f.cleanable}
    unknown = [i for i in items if i not in by_id]
    wanted = {"caches": ("cache",), "orphans": ("orphan",), "all": ("cache", "orphan")}[only]
    sel = [f for f in report.findings if f.cleanable and f.category in wanted
           and (not items or f.id in items)]
    out = []
    for f in sel:
        if any(g is not f and core.is_inside(f.path, g.path, windows) for g in sel):
            continue
        out.append(f)
    return out, unknown


def cmd_clean(a, env, lang):
    report = core.scan(env)
    windows = env.is_windows
    selected, unknown = select_clean(report, a.only, a.item, windows)
    messages = []
    for u in unknown:
        messages.append(t(lang, "clean.unknown_item", id=u))
    if unknown and a.item and not selected:
        for m in messages:
            print(m, file=sys.stderr)
        return 2
    running = a.apply and core.launcher_running(env)
    refused = []
    final = []
    for f in selected:
        if f.category == "orphan" and a.apply:
            if a.only != "orphans":
                refused.append(t(lang, "clean.orphan_needs_flag", id=f.id))
                continue
            if running:
                refused.append(t(lang, "clean.orphan_running", id=f.id))
                continue
            if core.is_referenced(f.path, report, windows):
                refused.append(t(lang, "clean.orphan_referenced", id=f.id))
                continue
        final.append(f)
    if running and not a.force and any(f.category == "cache" for f in final):
        if a.json:
            emit(a, {"refused": "launcher_running", "launcher": core.launcher_name(env)})
        else:
            print(t(lang, "clean.running", name=core.launcher_name(env)), file=sys.stderr)
        return 2
    result = {"apply": a.apply, "only": a.only, "selected": [f.to_dict() for f in final],
              "refused": refused + messages, "moved": [], "failed": [], "quarantine": None}
    if a.apply and final:
        res = quarantine.move_to_quarantine(env, final, a.quarantine)
        result.update(moved=res["moved"], failed=res["failed"], quarantine=res["quarantine"])
    rc = 1 if result["failed"] else 0
    if a.apply and not final and refused:
        rc = 2
    if a.json:
        emit(a, result)
        return rc
    print(t(lang, "clean.title", mode=t(lang, "mode.apply" if a.apply else "mode.dry")))
    print(t(lang, "clean.apply" if a.apply else "clean.dry"))
    _warnings(report, lang)
    for m in result["refused"]:
        print(m, file=sys.stderr)
    if not final:
        print(t(lang, "clean.nothing"))
        return rc
    print(render_table_cleanable(final, lang))
    for m in result["moved"]:
        print(t(lang, "clean.moved", path=m["path"], dest=m["dest"], gb=_gb(m["size_bytes"])))
    for fl in result["failed"]:
        print(t(lang, "clean.failed", path=fl["path"], err=fl["error"]), file=sys.stderr)
    if result["moved"]:
        gb = _gb(sum(m["size_bytes"] for m in result["moved"]))
        print(t(lang, "clean.done", n=len(result["moved"]), gb=gb, path=result["quarantine"]))
    return rc


def render_table_cleanable(findings, lang):
    rows = [(f.id, t(lang, "type." + f.category), _gb(f.size_bytes), "%s - %s" % (f.title, f.path))
            for f in findings]
    w0 = max(len(r[0]) for r in rows)
    w1 = max(len(r[1]) for r in rows)
    w2 = max(len(r[2]) for r in rows)
    return "\n".join("%s  %s  %s  %s" % (r[0].ljust(w0), r[1].ljust(w1), r[2].rjust(w2), r[3])
                     for r in rows)


def cmd_quarantine(a, env, lang):
    override = a.quarantine
    root = quarantine.quarantine_root(env, override)
    if a.qcommand == "list":
        entries = quarantine.list_entries(env, override)
        if a.json:
            emit(a, {"quarantine": root, "entries": [e for _s, _j, e in entries]})
            return 0
        print(t(lang, "q.title", path=root))
        if not entries:
            print(t(lang, "q.empty"))
        for _s, _j, e in entries:
            print(t(lang, "q.row", id=e["id"], status=e.get("status", "?"),
                    gb=_gb(e.get("size_bytes", 0)), original=e["original_path"]))
        return 0
    res = quarantine.restore(env, a.id, override)
    if a.json:
        emit(a, res)
        return 0 if not res["refused"] and not res["unknown"] else 1
    if res["unknown"]:
        print(t(lang, "q.unknown", id=res["unknown"]), file=sys.stderr)
        return 1
    for r in res["restored"]:
        print(t(lang, "q.restored", id=r["id"], original=r["original"]))
    for r in res["refused"]:
        why = t(lang, "q." + r["why"], path=r["path"]) if r["why"] in ("exists", "missing") else r["path"]
        print(t(lang, "q.refused", id=r["id"], why=why), file=sys.stderr)
    print(t(lang, "q.done", n=len(res["restored"])))
    return 1 if res["refused"] else 0


def cmd_gui(a, env, lang):
    from . import gui  # lazy: tkinter is optional
    return gui.run(env, lang)


def main(argv=None):
    args = build_parser().parse_args(argv)
    env = env_from_args(args)
    lang = args.lang or i18n.detect_lang(env.environ)
    handlers = {"scan": cmd_scan, "repair": cmd_repair, "restore": cmd_restore,
                "clean": cmd_clean, "quarantine": cmd_quarantine, "gui": cmd_gui}
    return handlers[args.command](args, env, lang)


if __name__ == "__main__":
    sys.exit(main())
