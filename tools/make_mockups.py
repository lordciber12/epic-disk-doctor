# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Generate illustrative SVG mockups of the dark GUI (deterministic, stdlib only).

They are drawings with made-up sample data, NOT screenshots.
Usage: python3 tools/make_mockups.py [output_dir]
"""
import os
import sys
from xml.sax.saxutils import escape

BG, CARD, ACCENT, ACCENT2 = "#0f1220", "#181c30", "#7c5cff", "#22d3ee"
OK, WARN, BAD, TEXT, MUTED = "#34d399", "#fbbf24", "#f87171", "#e6e8f2", "#8b90a8"
STATUS = {"ok": ("OK", OK), "moved": ("MOVIDO / MOVED", WARN), "broken": ("ROTO / BROKEN", BAD),
          "orphan": ("HUÉRFANO / ORPHAN", ACCENT), "cache": ("CACHE", ACCENT2)}
FOOTER = "Mockup / ilustrativo (datos de ejemplo) — not a real screenshot"
FONT = "Segoe UI, Helvetica, Arial, sans-serif"
W, H = 1060, 700
SIDE = 210
NAV = ("summary", "games", "cleanup", "quarantine", "backups")
NAV_LABEL = {"summary": "Resumen / Summary", "games": "Juegos / Games", "cleanup": "Limpieza / Cleanup",
             "quarantine": "Cuarentena / Quarantine", "backups": "Copias / Backups"}

# (title, path, GB, status) - fictitious data
GAMES = [("Example Game Alpha", "D:\\Juegos\\ExampleAlpha", 96.4, "moved"),
         ("Example Game Beta", "E:\\Epic\\ExampleBeta", 58.2, "ok"),
         ("Example Game Gamma", "/mnt/disk2/Games/ExampleGamma", 41.7, "broken"),
         ("Example Game Delta", "D:\\Juegos\\ExampleDelta", 23.9, "ok"),
         ("Example Game Epsilon", "E:\\Epic\\ExampleEpsilon", 12.3, "ok")]
CLEAN = [("Orphan folder orphan-1a2b3c4d", "D:\\Juegos\\OldLeftovers", 34.6, "orphan", True),
         ("Launcher webcache", "%LOCALAPPDATA%\\EpicGamesLauncher\\Saved\\webcache", 2.8, "cache", True),
         ("Partial downloads (.egstore\\bps)", "D:\\Juegos\\ExampleAlpha\\.egstore\\bps", 1.9, "cache", True),
         ("Launcher logs", "%LOCALAPPDATA%\\EpicGamesLauncher\\Saved\\Logs", 0.4, "cache", False)]


def f1(v):
    return "%.1f" % v


class Svg:
    def __init__(self):
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def rect(self, x, y, w, h, fill, r=0, extra=""):
        self.add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"%s/>'
                 % (f1(x), f1(y), f1(w), f1(h), r, fill, extra))

    def text(self, x, y, s, size=12, fill=TEXT, weight="normal", anchor="start"):
        self.add('<text x="%s" y="%s" font-size="%s" fill="%s" font-weight="%s" text-anchor="%s">%s</text>'
                 % (f1(x), f1(y), size, fill, weight, anchor, escape(s)))

    def render(self, title):
        head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
                'font-family="%s" role="img" aria-labelledby="t">\n<title id="t">%s</title>\n'
                '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
                '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient></defs>\n'
                % (W, H, W, H, FONT, escape(title), ACCENT, ACCENT2))
        return head + "\n".join(self.parts) + "\n</svg>\n"


def nav_icon(s, key, cx, cy, color):
    """Small geometric sidebar icons (no font glyphs needed)."""
    if key == "summary":
        s.add('<circle cx="%s" cy="%s" r="8" fill="none" stroke="%s" stroke-width="2"/>'
              '<circle cx="%s" cy="%s" r="3.5" fill="%s"/>' % (cx, cy, color, cx, cy, color))
    elif key == "games":
        s.add('<rect x="%s" y="%s" width="16" height="16" rx="3" fill="none" stroke="%s" stroke-width="2"/>'
              '<rect x="%s" y="%s" width="6" height="6" fill="%s"/>' % (cx - 8, cy - 8, color, cx - 3, cy - 3, color))
    elif key == "cleanup":
        s.add('<path d="M%s %s L%s %s L%s %s L%s %s L%s %s L%s %s L%s %s L%s %s Z" fill="%s"/>'
              % (cx, cy - 9, cx + 3, cy - 3, cx + 9, cy, cx + 3, cy + 3, cx, cy + 9, cx - 3, cy + 3,
                 cx - 9, cy, cx - 3, cy - 3, color))
    elif key == "quarantine":
        s.add('<rect x="%s" y="%s" width="16" height="14" rx="2" fill="none" stroke="%s" stroke-width="2"/>'
              '<rect x="%s" y="%s" width="8" height="3" fill="%s"/>' % (cx - 8, cy - 7, color, cx - 4, cy - 3, color))
    else:
        s.add('<path d="M%s %s A8 8 0 1 1 %s %s" fill="none" stroke="%s" stroke-width="2"/>'
              '<path d="M%s %s l-5 -1 l3 -5 Z" fill="%s"/>'
              % (cx - 7, cy - 3, cx - 3, cy + 7, color, cx - 7, cy - 3, color))


def chip(s, x_right, y, status):
    label, color = STATUS[status]
    w = 14 + 7.2 * len(label)
    s.rect(x_right - w, y, w, 22, color, 11, ' opacity="0.22"')
    s.text(x_right - w / 2, y + 15, label, 10, color, "bold", "middle")


def base(active, lang_note=True):
    s = Svg()
    s.rect(0, 0, W, H, BG)
    s.rect(0, 0, SIDE, H, CARD)
    # logo mark
    s.add('<rect x="22" y="28" width="52" height="52" rx="14" fill="url(#g)"/>')
    s.rect(44, 38, 8, 32, "#ffffff", 2)
    s.rect(32, 50, 32, 8, "#ffffff", 2)
    s.text(90, 50, "Epic Disk", 15, TEXT, "bold")
    s.text(90, 72, "Doctor", 15, ACCENT2, "bold")
    y = 130
    for key in NAV:
        on = key == active
        if on:
            s.rect(12, y, 186, 42, ACCENT, 10, ' opacity="0.3"')
        nav_icon(s, key, 34, y + 21, ACCENT2 if on else MUTED)
        s.text(60, y + 26, NAV_LABEL[key].split(" / ")[0], 12, TEXT)
        y += 50
    s.text(24, H - 90, "Idioma / Language", 10, MUTED)
    s.rect(24, H - 76, 62, 28, ACCENT, 8)
    s.text(55, H - 57, "ES", 11, TEXT, "bold", "middle")
    s.rect(94, H - 76, 62, 28, BG, 8)
    s.text(125, H - 57, "EN", 11, TEXT, "bold", "middle")
    # footer
    s.text(SIDE + (W - SIDE) / 2.0, H - 16, FOOTER, 11, MUTED, "normal", "middle")
    return s


def header(s, title):
    s.text(SIDE + 30, 56, title, 24, TEXT, "bold")
    # dry-run toggle top-right
    x = W - 30
    s.text(x - 52, 54, "Solo vista previa (simulacro) / Preview only (dry-run)", 11, MUTED, "normal", "end")
    s.rect(x - 40, 38, 40, 22, OK, 11)
    s.add('<circle cx="%s" cy="49" r="8" fill="%s"/>' % (x - 11, TEXT))


def rows(s, x, y, w, data, selectable=False):
    maxv = max(r[2] for r in data)
    pad = 34 if selectable else 0
    for r in data:
        title, path, gb, status = r[:4]
        s.rect(x, y, w, 70, CARD, 12)
        if selectable:
            on = r[4]
            s.add('<rect x="%s" y="%s" width="16" height="16" fill="%s" stroke="%s" stroke-width="2"/>'
                  % (x + 16, y + 14, ACCENT2 if on else CARD, ACCENT2))
            if on:
                s.add('<path d="M%s %s l4 4 l7 -8" fill="none" stroke="%s" stroke-width="2"/>'
                      % (x + 19, y + 23, BG))
        tx = x + 16 + pad
        s.text(tx, y + 22, title, 13, TEXT, "bold")
        s.text(tx, y + 42, path, 10, MUTED)
        chip(s, x + w - 16, y + 8, status)
        s.text(x + w - 120, y + 23, "%s GB" % f1(gb), 12, TEXT, "bold", "end")
        px = w - 32 - pad
        s.rect(tx, y + 54, px, 6, BG, 3)
        s.rect(tx, y + 54, max(4, px * gb / maxv), 6, STATUS[status][1], 3)
        y += 80
    return y


def button(s, x, y, w, h, label, fill=ACCENT):
    s.rect(x, y, w, h, fill, 10)
    s.text(x + w / 2.0, y + h / 2.0 + 4, label, 12, TEXT, "bold", "middle")


def mock_summary():
    s = base("summary")
    x, w = SIDE + 30, W - SIDE - 60
    header(s, "Resumen / Summary")
    total = sum(g[2] for g in GAMES) + sum(c[2] for c in CLEAN)
    reclaim = sum(c[2] for c in CLEAN if c[4])
    cards = (("Total encontrado / Total found", f1(total) + " GB", ACCENT),
             ("Recuperable / Reclaimable", f1(reclaim) + " GB", OK),
             ("Juegos / Games", str(len(GAMES)), ACCENT2),
             ("Requieren atención / Need attention", "2", WARN))
    gap = 16
    cw = (w - gap * 3) / 4.0
    for i, (label, val, col) in enumerate(cards):
        x0 = x + i * (cw + gap)
        s.rect(x0, 90, cw, 110, CARD, 14)
        s.rect(x0 + 14, 104, 6, 20, col, 3)
        s.text(x0 + 30, 119, label, 10, MUTED)
        s.text(x0 + 16, 168, val, 24, TEXT, "bold")
    button(s, x, 220, 190, 36, "Escanear de nuevo / Scan again")
    top = sorted(GAMES[:3] + [(c[0], c[1], c[2], c[3]) for c in CLEAN[:2]], key=lambda r: -r[2])
    rows(s, x, 276, w, top)
    return s.render("Epic Disk Doctor - summary mockup (illustrative sample data)")


def mock_games():
    s = base("games")
    x, w = SIDE + 30, W - SIDE - 60
    header(s, "Juegos / Games")
    rows(s, x, 90, w, GAMES)
    button(s, x, 90 + 80 * len(GAMES) + 8, 230, 36, "Reparar registros / Repair records")
    return s.render("Epic Disk Doctor - games mockup (illustrative sample data)")


def mock_clean():
    s = base("cleanup")
    x, w = SIDE + 30, W - SIDE - 60
    header(s, "Limpieza / Cleanup")
    y = rows(s, x, 90, w, CLEAN, selectable=True)
    button(s, x, y + 8, 300, 36, "Mover a cuarentena / Move to quarantine")
    s.text(x + 316, y + 31, "Nada se borra; se puede restaurar. / Nothing is deleted; restorable.", 11, MUTED)
    return s.render("Epic Disk Doctor - cleanup mockup (illustrative sample data)")


def main(argv):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = argv[1] if len(argv) > 1 else os.path.join(root, "assets")
    os.makedirs(out, exist_ok=True)
    for name, fn in (("mockup-summary.svg", mock_summary), ("mockup-games.svg", mock_games),
                     ("mockup-clean.svg", mock_clean)):
        with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(fn())
        print("wrote", os.path.join(out, name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
