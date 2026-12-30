# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Pure helpers for the GUI (no tkinter, no filesystem access): palette,
easing, number formatting and the row/summary view-model built from a scan."""

GB = 1024 ** 3

# Dark theme palette
BG = "#0f1220"
CARD = "#181c30"
ACCENT = "#7c5cff"
ACCENT2 = "#22d3ee"
OK = "#34d399"
WARN = "#fbbf24"
BAD = "#f87171"
TEXT = "#e6e8f2"
MUTED = "#8b90a8"

STATUS_COLORS = {"ok": OK, "moved": WARN, "broken": BAD, "orphan": ACCENT, "cache": ACCENT2}
# scan finding category -> UI status
_CATEGORY_STATUS = {"moved": "moved", "missing": "broken", "orphan": "orphan",
                    "cache": "cache", "info": "ok"}

UI_STRINGS = {
    "en": {
        "nav.summary": "Summary", "nav.games": "Games", "nav.cleanup": "Cleanup",
        "nav.quarantine": "Quarantine", "nav.backups": "Backups",
        "status.ok": "OK", "status.moved": "MOVED", "status.broken": "BROKEN",
        "status.orphan": "ORPHAN", "status.cache": "CACHE",
        "card.total": "Total found", "card.reclaim": "Reclaimable",
        "card.games": "Games", "card.problems": "Need attention",
        "btn.scan": "Scan again", "btn.repair": "Repair records", "btn.quarantine": "Move to quarantine",
        "btn.restore": "Restore", "btn.restore_all": "Restore all", "btn.restore_backup": "Restore latest backup",
        "chk.dry": "Preview only (dry-run)", "chk.apply": "Apply for real",
        "scanning": "Scanning...", "empty": "Nothing here.", "lang": "Language",
        "dlg.confirm": "Confirm", "dlg.preview": "Preview (nothing changed)",
        "dlg.ok": "Yes, do it", "dlg.cancel": "Cancel", "dlg.close": "Close",
        "dlg.repair": "These record files will be edited (backup first):",
        "dlg.quarantine": "These folders will be MOVED to quarantine (nothing is deleted, you can restore them):",
        "dlg.restore": "These items will be moved back:",
        "dlg.backup_restore": "These record files will be overwritten from the backup:",
        "dlg.nothing_deleted": "Nothing is deleted.",
        "dlg.backup_first": "A backup of all record files is made first.",
        "msg.running": "{name} is running. Close it first.",
        "msg.none": "Nothing to do.", "msg.done": "Done: {n} item(s).",
        "msg.failed": "Failed: {n} item(s).", "msg.error": "Error: {err}",
        "msg.backup": "Backup: {path}", "msg.quarantine": "Quarantine: {path}",
        "msg.select": "Click rows to select them.",
        "msg.scan_done": "Scan finished: {n} findings.",
        "msg.dry_hint": "Dry-run is ON: actions only show a preview.",
    },
    "es": {
        "nav.summary": "Resumen", "nav.games": "Juegos", "nav.cleanup": "Limpieza",
        "nav.quarantine": "Cuarentena", "nav.backups": "Copias",
        "status.ok": "OK", "status.moved": "MOVIDO", "status.broken": "ROTO",
        "status.orphan": "HUERFANO", "status.cache": "CACHE",
        "card.total": "Total encontrado", "card.reclaim": "Recuperable",
        "card.games": "Juegos", "card.problems": "Requieren atencion",
        "btn.scan": "Escanear de nuevo", "btn.repair": "Reparar registros", "btn.quarantine": "Mover a cuarentena",
        "btn.restore": "Restaurar", "btn.restore_all": "Restaurar todo", "btn.restore_backup": "Restaurar ultima copia",
        "chk.dry": "Solo vista previa (simulacro)", "chk.apply": "Aplicar de verdad",
        "scanning": "Escaneando...", "empty": "Nada por aqui.", "lang": "Idioma",
        "dlg.confirm": "Confirmar", "dlg.preview": "Vista previa (nada cambio)",
        "dlg.ok": "Si, hacerlo", "dlg.cancel": "Cancelar", "dlg.close": "Cerrar",
        "dlg.repair": "Se editaran estos archivos de registro (antes se hace copia):",
        "dlg.quarantine": "Estas carpetas se MOVERAN a cuarentena (no se borra nada, se pueden restaurar):",
        "dlg.restore": "Estos elementos se devolveran a su sitio:",
        "dlg.backup_restore": "Estos archivos de registro se sobrescribiran desde la copia:",
        "dlg.nothing_deleted": "No se borra nada.",
        "dlg.backup_first": "Antes se hace una copia de todos los archivos de registro.",
        "msg.running": "{name} esta abierto. Cierralo primero.",
        "msg.none": "Nada que hacer.", "msg.done": "Hecho: {n} elemento(s).",
        "msg.failed": "Fallaron: {n} elemento(s).", "msg.error": "Error: {err}",
        "msg.backup": "Copia: {path}", "msg.quarantine": "Cuarentena: {path}",
        "msg.select": "Pulsa las filas para seleccionarlas.",
        "msg.scan_done": "Escaneo terminado: {n} hallazgos.",
        "msg.dry_hint": "Simulacro ACTIVO: las acciones solo muestran una vista previa.",
    },
}


def ui(lang, key, **kw):
    table = UI_STRINGS.get(lang) or UI_STRINGS["en"]
    text = table.get(key) or UI_STRINGS["en"].get(key, key)
    return text.format(**kw) if kw else text


# ------------------------------------------------------------------ math
def _clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else float(x)


def ease_out_cubic(t):
    """0..1 -> 0..1, fast start and gentle stop. Input is clamped."""
    t = _clamp01(t)
    return 1 - (1 - t) ** 3


def bar_width(value, max_value, px):
    """Pixel width of a bar for value/max_value inside px pixels (int, clamped).
    Any positive value gets at least 2 px so it stays visible."""
    if max_value <= 0 or value <= 0 or px <= 0:
        return 0
    w = int(round(px * min(float(value) / max_value, 1.0)))
    return min(int(px), max(2, w))


def format_gb(nbytes, lang="en"):
    """'1.50 GB' (en) or '1,50 GB' (es)."""
    text = "%.2f" % (max(nbytes, 0) / GB)
    if lang == "es":
        text = text.replace(".", ",")
    return text + " GB"


def count_up(value, t):
    """Value shown at animation progress t (eased, clamped to 0..value)."""
    return value * ease_out_cubic(t)


# ------------------------------------------------------------ view-model
def build_rows(report):
    """core.Report -> list of {title, status, gb, bytes, path}.
    Findings come first (already sorted by size), then healthy games taken
    from install records whose folder was not reported as moved/missing."""
    rows = []
    broken_locations = set()
    for f in report.findings:
        old = f.extra.get("old_path") if isinstance(f.extra, dict) else None
        if old:
            broken_locations.add(old)
        rows.append({"title": f.title, "status": _CATEGORY_STATUS.get(f.category, "ok"),
                     "gb": round(f.size_bytes / GB, 3), "bytes": f.size_bytes,
                     "path": f.path, "id": f.id, "cleanable": bool(f.cleanable)})
    seen = set()
    for r in report.records:
        key = (r.app_name or r.title, r.install_location)
        if r.install_location in broken_locations or key in seen:
            continue
        seen.add(key)
        rows.append({"title": r.title or r.app_name, "status": "ok",
                     "gb": round(r.install_size / GB, 3), "bytes": r.install_size,
                     "path": r.install_location, "id": "", "cleanable": False})
    return rows


def summary(report):
    """Totals for the summary cards."""
    rows = build_rows(report)
    counts = {s: 0 for s in STATUS_COLORS}
    for r in rows:
        counts[r["status"]] += 1
    return {
        "total_bytes": sum(f.size_bytes for f in report.findings),
        "reclaimable_bytes": sum(f.size_bytes for f in report.findings if f.cleanable),
        "games": sum(1 for r in rows if r["status"] == "ok" and not r["id"])
                 + counts["moved"] + counts["broken"],
        "problems": counts["moved"] + counts["broken"] + counts["orphan"],
        "counts": counts,
        "max_bytes": max([r["bytes"] for r in rows] or [0]),
    }
