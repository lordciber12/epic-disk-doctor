# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Dark tkinter GUI (Canvas cards). tkinter is imported lazily so the CLI works
without it. Everything destructive goes through the same functions as the CLI
(repair.run_repair, quarantine.move_to_quarantine); nothing is ever deleted,
records are backed up first, and dry-run (preview only) is the default."""
import json
import math
import os
import queue
import threading
import time

from . import core, fsutil, quarantine, repair
from .cli import select_clean
from .ui_model import (ACCENT, ACCENT2, BG, CARD, MUTED, OK, STATUS_COLORS, TEXT,
                       WARN, bar_width, build_rows, count_up, format_gb, summary, ui)

tk = None  # set by _load_tk()

NAV = (("summary", "\u25c9"), ("games", "\u25a3"), ("cleanup", "\u2726"),
       ("quarantine", "\u25a4"), ("backups", "\u21ba"))
ANIM_MS = 800        # duration of one count-up / bar animation
STAGGER_MS = 35      # delay between consecutive rows
MAX_ROWS = 300
FONT = "Segoe UI"
NO_TK_MESSAGE = (
    "La interfaz grafica necesita tkinter, que no esta instalado.\n"
    "  Windows: reinstala Python marcando 'tcl/tk and IDLE'.  Debian/Ubuntu: sudo apt install python3-tk\n"
    "The graphical interface needs tkinter, which is not installed.\n"
    "  Windows: reinstall Python with 'tcl/tk and IDLE' ticked.  Debian/Ubuntu: sudo apt install python3-tk\n"
    "Puedes usar la linea de comandos / You can use the command line: epic-disk-doctor scan")
NO_DISPLAY_MESSAGE = (
    "No se pudo abrir una ventana (sin pantalla disponible): {err}\n"
    "Could not open a window (no display available): {err}\n"
    "Puedes usar la linea de comandos / You can use the command line: epic-disk-doctor scan")


def _load_tk():
    global tk
    try:
        import tkinter
    except ImportError:
        return False
    tk = tkinter
    return True


def ellipsize(text, n):
    text = text or ""
    return text if len(text) <= n else text[:max(n - 1, 1)] + "\u2026"


def _mix(c1, c2, f):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * f) for x, y in zip(a, b))


class App:
    def __init__(self, root, env, lang):
        self.root, self.env, self.lang = root, env, lang
        self.report = None
        self.rows = []
        self.sm = None
        self.page = "summary"
        self.dry = True
        self.scanning = False
        self.busy = False
        self.keep_msgs = False
        self.selected = set()
        self.msgs = []
        self.q = queue.Queue()
        self.q_entries = []
        self.backups = []
        self.bars = []       # (item, x, y0, y1, value, max, px, delay_ms)
        self.counters = []   # (item, value, kind, delay_ms)
        self.logo = []
        self.t0 = time.monotonic()
        self._tag = 0
        self._redraw_job = None
        self._pending_q = []

        root.title("Epic Disk Doctor")
        root.geometry("1060x700")
        root.minsize(820, 520)
        root.configure(bg=BG)
        self.side = tk.Canvas(root, width=210, bg=CARD, highlightthickness=0)
        self.side.pack(side="left", fill="y")
        self.main = tk.Canvas(root, bg=BG, highlightthickness=0)
        self.main.pack(side="left", fill="both", expand=True)
        self.main.bind("<Configure>", self._on_resize)
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            root.bind_all(ev, self._wheel)
        self.draw_all()
        self.root.after(40, self._tick)
        self.root.after(80, self._poll)
        self.start_scan()

    # ------------------------------------------------------------ helpers
    def s(self, key, **kw):
        return ui(self.lang, key, **kw)

    def say(self, *pairs):
        self.msgs = [p if isinstance(p, tuple) else (p, {}) for p in pairs]

    def _newtag(self):
        self._tag += 1
        return "t%d" % self._tag

    def _wheel(self, e):
        if getattr(e, "num", 0) == 4:
            d = -1
        elif getattr(e, "num", 0) == 5:
            d = 1
        else:
            d = -1 if e.delta > 0 else 1
        self.main.yview_scroll(d * 3, "units")

    def _on_resize(self, _e):
        if self._redraw_job:
            self.root.after_cancel(self._redraw_job)
        self._redraw_job = self.root.after(60, self.draw_main)

    def rrect(self, c, x0, y0, x1, y1, r, fill, outline="", tags=()):
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
               x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        return c.create_polygon(pts, smooth=True, fill=fill, outline=outline, tags=tags)

    def hand(self, c, tag, cmd):
        c.tag_bind(tag, "<Button-1>", lambda _e: cmd())
        c.tag_bind(tag, "<Enter>", lambda _e: c.configure(cursor="hand2"))
        c.tag_bind(tag, "<Leave>", lambda _e: c.configure(cursor=""))

    def button(self, c, x, y, w, h, text, cmd, fill=ACCENT, fg=TEXT):
        tag = self._newtag()
        self.rrect(c, x, y, x + w, y + h, 10, fill, tags=(tag,))
        c.create_text(x + w / 2, y + h / 2, text=text, fill=fg, font=(FONT, 10, "bold"), tags=(tag,))
        self.hand(c, tag, cmd)

    def chip(self, c, x1, y, status, tags=()):
        color = STATUS_COLORS[status]
        w = 92
        self.rrect(c, x1 - w, y, x1, y + 22, 11, _mix(CARD, color, 0.18), color, tags)
        c.create_text(x1 - w / 2, y + 11, text=self.s("status." + status), fill=color,
                      font=(FONT, 8, "bold"), tags=tags)

    # ------------------------------------------------------------ drawing
    def draw_all(self):
        self.draw_side()
        self.draw_main()

    def draw_side(self):
        c = self.side
        c.delete("all")
        cx, cy = 52, 56
        ring = c.create_oval(cx - 26, cy - 26, cx + 26, cy + 26, outline=ACCENT, width=2)
        blob = c.create_oval(cx - 16, cy - 16, cx + 16, cy + 16, fill=ACCENT, outline="")
        self.logo = [ring, blob]
        c.create_text(cx, cy, text="+", fill=TEXT, font=(FONT, 16, "bold"))
        c.create_text(92, 44, text="Epic Disk", anchor="w", fill=TEXT, font=(FONT, 13, "bold"))
        c.create_text(92, 66, text="Doctor", anchor="w", fill=ACCENT2, font=(FONT, 13, "bold"))
        y = 130
        for key, icon in NAV:
            tag = self._newtag()
            active = key == self.page
            self.rrect(c, 12, y, 198, y + 42, 10, _mix(CARD, ACCENT, 0.3) if active else CARD, tags=(tag,))
            c.create_text(34, y + 21, text=icon, fill=ACCENT2 if active else MUTED,
                          font=(FONT, 15), tags=(tag,))
            c.create_text(60, y + 21, text=self.s("nav." + key), anchor="w", fill=TEXT,
                          font=(FONT, 11), tags=(tag,))
            self.hand(c, tag, lambda k=key: self.go(k))
            y += 50
        h = max(self.side.winfo_height(), 600)
        c.create_text(24, h - 78, text=self.s("lang"), anchor="w", fill=MUTED, font=(FONT, 9))
        for i, code in enumerate(("es", "en")):
            self.button(c, 24 + i * 70, h - 62, 62, 28, code.upper(),
                        lambda cd=code: self.set_lang(cd), fill=ACCENT if self.lang == code else BG)

    def start_anim(self):
        self.t0 = time.monotonic()

    def draw_main(self):
        self._redraw_job = None
        c = self.main
        c.delete("all")
        self.bars, self.counters = [], []
        W = max(c.winfo_width(), 700) - 56
        x = 28
        c.create_text(x, 30, text=self.s("nav." + self.page), anchor="w", fill=TEXT,
                      font=(FONT, 20, "bold"))
        y = 62
        if self.scanning:
            c.create_text(x, y, text=self.s("scanning"), anchor="w", fill=ACCENT2, font=(FONT, 10))
            y += 22
        for key, kw in self.msgs:
            c.create_text(x, y, text=ellipsize(self.s(key, **kw), int(W / 6.5)), anchor="w",
                          fill=MUTED, font=(FONT, 10))
            y += 20
        y += 10
        if self.report is not None or self.page in ("quarantine", "backups"):
            y = getattr(self, "page_" + self.page)(c, x, y, W)
        c.configure(scrollregion=(0, 0, W + 56, y + 30))

    def page_summary(self, c, x, y, W):
        if self.sm is None:
            return y
        sm = self.sm
        gap = 16
        cw = (W - gap * 3) / 4.0
        cards = (("card.total", sm["total_bytes"], "gb", ACCENT),
                 ("card.reclaim", sm["reclaimable_bytes"], "gb", OK),
                 ("card.games", sm["games"], "int", ACCENT2),
                 ("card.problems", sm["problems"], "int", WARN if sm["problems"] else OK))
        for i, (label, value, kind, color) in enumerate(cards):
            x0 = x + i * (cw + gap)
            self.rrect(c, x0, y, x0 + cw, y + 110, 14, CARD)
            self.rrect(c, x0 + 14, y + 14, x0 + 20, y + 34, 3, color)
            c.create_text(x0 + 30, y + 24, text=self.s(label), anchor="w", fill=MUTED, font=(FONT, 10))
            item = c.create_text(x0 + 16, y + 68, text="", anchor="w", fill=TEXT, font=(FONT, 22, "bold"))
            self.counters.append((item, value, kind, i * STAGGER_MS))
        y += 130
        self.button(c, x, y, 170, 36, self.s("btn.scan"), self.rescan)
        y += 56
        top = sorted(self.rows, key=lambda r: -r["bytes"])[:8]
        return self.draw_rows(c, x, y, W, top, selectable=False)

    def page_games(self, c, x, y, W):
        self.draw_dry_toggle(c, x + W - 250, y - 6)
        self.button(c, x, y - 6, 190, 34, self.s("btn.repair"), self.act_repair)
        rows = [r for r in self.rows
                if r["status"] in ("moved", "broken") or (r["status"] == "ok" and not r["id"])]
        return self.draw_rows(c, x, y + 44, W, rows, selectable=False)

    def page_cleanup(self, c, x, y, W):
        self.draw_dry_toggle(c, x + W - 250, y - 6)
        self.button(c, x, y - 6, 210, 34, self.s("btn.quarantine"), self.act_quarantine)
        c.create_text(x + 226, y + 11, text=self.s("msg.select"), anchor="w", fill=MUTED, font=(FONT, 9))
        rows = [r for r in self.rows if r["cleanable"]]
        return self.draw_rows(c, x, y + 44, W, rows, selectable=True)

    def page_quarantine(self, c, x, y, W):
        self.button(c, x, y - 6, 170, 34, self.s("btn.restore"), lambda: self.act_restore_q(False))
        self.button(c, x + 184, y - 6, 170, 34, self.s("btn.restore_all"),
                    lambda: self.act_restore_q(True), fill=CARD)
        rows = []
        for _s, _j, e in self.q_entries:
            live = e.get("status") == "quarantined"
            rows.append({"title": e.get("title", "?"), "status": "cache" if live else "ok",
                         "bytes": e.get("size_bytes", 0), "path": e.get("original_path", ""),
                         "id": e.get("id", ""), "cleanable": live})
        return self.draw_rows(c, x, y + 44, W, rows, selectable=True)

    def page_backups(self, c, x, y, W):
        self.draw_dry_toggle(c, x + W - 250, y - 6)
        self.button(c, x, y - 6, 240, 34, self.s("btn.restore_backup"), self.act_restore_backup)
        y += 52
        if not self.backups:
            c.create_text(x, y, text=self.s("empty"), anchor="w", fill=MUTED, font=(FONT, 11))
            return y + 30
        for name, created, n in self.backups[:MAX_ROWS]:
            self.rrect(c, x, y, x + W, y + 56, 12, CARD)
            c.create_text(x + 16, y + 20, text=name, anchor="w", fill=TEXT, font=(FONT, 11, "bold"))
            c.create_text(x + 16, y + 40, text="%s  -  %d" % (created, n), anchor="w", fill=MUTED,
                          font=(FONT, 9))
            y += 66
        return y

    def draw_dry_toggle(self, c, x, y):
        tag = self._newtag()
        self.rrect(c, x, y + 6, x + 46, y + 28, 11, OK if self.dry else BG, MUTED, (tag,))
        kx = x + 35 if self.dry else x + 11
        c.create_oval(kx - 8, y + 9, kx + 8, y + 25, fill=TEXT, outline="", tags=(tag,))
        c.create_text(x + 56, y + 17, text=self.s("chk.dry" if self.dry else "chk.apply"), anchor="w",
                      fill=OK if self.dry else WARN, font=(FONT, 9, "bold"), tags=(tag,))
        self.hand(c, tag, self.toggle_dry)

    def draw_rows(self, c, x, y, W, rows, selectable):
        if not rows:
            c.create_text(x, y, text=self.s("empty"), anchor="w", fill=MUTED, font=(FONT, 11))
            return y + 30
        maxv = max([r["bytes"] for r in rows] or [0])
        pad = 34 if selectable else 0
        for i, r in enumerate(rows[:MAX_ROWS]):
            tag = self._newtag()
            self.rrect(c, x, y, x + W, y + 70, 12, CARD, tags=(tag,))
            tx = x + 16 + pad
            if selectable:
                on = r["id"] in self.selected
                c.create_rectangle(x + 16, y + 14, x + 32, y + 30, outline=ACCENT2, width=2,
                                   fill=ACCENT2 if on else CARD, tags=(tag,))
                if on:
                    c.create_text(x + 24, y + 22, text="\u2713", fill=BG, font=(FONT, 9, "bold"), tags=(tag,))
                if r["cleanable"]:
                    self.hand(c, tag, lambda k=r["id"]: self.toggle_sel(k))
            c.create_text(tx, y + 18, text=ellipsize(r["title"], int(W / 9)), anchor="w", fill=TEXT,
                          font=(FONT, 11, "bold"), tags=(tag,))
            c.create_text(tx, y + 40, text=ellipsize(r["path"], int(W / 7)), anchor="w", fill=MUTED,
                          font=(FONT, 9), tags=(tag,))
            self.chip(c, x + W - 16, y + 8, r["status"], (tag,))
            gbt = c.create_text(x + W - 120, y + 19, text="", anchor="e", fill=TEXT,
                                font=(FONT, 10, "bold"), tags=(tag,))
            delay = min(i * STAGGER_MS, 600)
            self.counters.append((gbt, r["bytes"], "gb", delay))
            bx, by, px = tx, y + 54, W - 32 - pad
            self.rrect(c, bx, by, bx + px, by + 6, 3, BG, tags=(tag,))
            bar = self.rrect(c, bx, by, bx + 2, by + 6, 3, STATUS_COLORS[r["status"]], tags=(tag,))
            self.bars.append((bar, bx, by, by + 6, r["bytes"], maxv, px, delay))
            y += 80
        self._apply_anim()
        return y

    # ---------------------------------------------------------- animation
    def _apply_anim(self):
        elapsed = (time.monotonic() - self.t0) * 1000
        c = self.main
        for item, bx, y0, y1, value, maxv, px, delay in self.bars:
            t = (elapsed - delay) / float(ANIM_MS)
            w = max(bar_width(count_up(value, t), maxv, px), 1)
            c.coords(item, *self._bar_pts(bx, y0, bx + w, y1))
        for item, value, kind, delay in self.counters:
            v = count_up(value, (elapsed - delay) / float(ANIM_MS))
            c.itemconfigure(item, text=format_gb(v, self.lang) if kind == "gb" else str(int(round(v))))

    @staticmethod
    def _bar_pts(x0, y0, x1, y1):
        r = min(3, max((x1 - x0) / 2.0, 0.5))
        return [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
                x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]

    def _tick(self):
        now = time.monotonic()
        if self.scanning and len(self.logo) == 2:
            k = (math.sin(now * 6) + 1) / 2
            cx, cy = 52, 56
            r = 26 + 3 + 5 * k
            self.side.coords(self.logo[0], cx - r, cy - r, cx + r, cy + r)
            self.side.itemconfigure(self.logo[0], outline=_mix(ACCENT, ACCENT2, k))
            r2 = 16 + 3 * k
            self.side.coords(self.logo[1], cx - r2, cy - r2, cx + r2, cy + r2)
        if (self.bars or self.counters) and (now - self.t0) * 1000 < ANIM_MS + 600 + 2 * STAGGER_MS:
            self._apply_anim()
        self.root.after(33, self._tick)

    # -------------------------------------------------------- navigation
    def go(self, page):
        self.page = page
        self.msgs = []
        if page == "quarantine":
            self.load_quarantine()
        elif page == "backups":
            self.load_backups()
        self.start_anim()
        self.main.yview_moveto(0)
        self.draw_all()

    def set_lang(self, lang):
        self.lang = lang
        self.draw_all()

    def toggle_dry(self):
        self.dry = not self.dry
        self.draw_main()

    def toggle_sel(self, key):
        self.selected.symmetric_difference_update([key])
        self.draw_main()

    def load_quarantine(self):
        try:
            self.q_entries = quarantine.list_entries(self.env)
        except OSError:
            self.q_entries = []

    def load_backups(self):
        out = []
        for e in fsutil.list_dir(repair.backups_root(self.env)):
            try:
                with open(os.path.join(e.path, "manifest.json"), "r", encoding="utf-8") as fh:
                    m = json.load(fh)
                out.append((e.name, str(m.get("created_utc", "")), len(m.get("files", []))))
            except (OSError, ValueError, AttributeError):
                continue
        self.backups = sorted(out, reverse=True)

    # ------------------------------------------------------- background
    def run_bg(self, job, done):
        self.busy = True

        def work():
            try:
                res, err = job(), None
            except Exception as exc:  # shown to the user, never crashes the UI
                res, err = None, exc
            self.q.put((done, res, err))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        try:
            while True:
                done, res, err = self.q.get_nowait()
                self.busy = False
                done(res, err)
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    def rescan(self):
        self.start_scan()

    def start_scan(self, keep_msgs=False):
        if self.busy:
            return
        self.scanning = True
        self.keep_msgs = keep_msgs
        if not keep_msgs:
            self.say()
        self.draw_main()
        self.run_bg(lambda: core.scan(self.env), self._scan_done)

    def _scan_done(self, report, err):
        self.scanning = False
        keep = self.msgs if self.keep_msgs else []
        if err is not None:
            self.say(("msg.error", {"err": str(err)}))
        else:
            self.report = report
            self.rows = build_rows(report)
            self.sm = summary(report)
            self.selected = {f.id for f in report.findings if f.cleanable and f.category == "cache"}
            self.say(("msg.scan_done", {"n": len(report.findings)}))
            if self.dry and self.page in ("games", "cleanup", "backups"):
                self.msgs.append(("msg.dry_hint", {}))
            self.msgs = keep + self.msgs
        if self.page == "quarantine":
            self.load_quarantine()
        elif self.page == "backups":
            self.load_backups()
        self.start_anim()
        self.draw_main()

    def _guard(self):
        return self.busy or self.report is None

    def _after_action(self, err, res):
        self.draw_main()
        if err is None and res is not None:
            self.root.after(50, lambda: self.start_scan(True))

    # ----------------------------------------------------------- dialogs
    def dialog(self, title_key, header, lines, notes, on_ok=None):
        """Modal list of exactly what will be touched. on_ok None = preview only."""
        win = tk.Toplevel(self.root)
        win.title(self.s(title_key))
        win.configure(bg=BG)
        win.geometry("760x460")
        win.transient(self.root)
        tk.Label(win, text=header, bg=BG, fg=TEXT, font=(FONT, 11, "bold"), justify="left",
                 wraplength=720, anchor="w").pack(fill="x", padx=16, pady=(14, 6))
        frame = tk.Frame(win, bg=BG)
        frame.pack(fill="both", expand=True, padx=16)
        sb = tk.Scrollbar(frame)
        sb.pack(side="right", fill="y")
        box = tk.Text(frame, bg=CARD, fg=TEXT, relief="flat", font=("Consolas", 9), wrap="none",
                      yscrollcommand=sb.set)
        box.pack(side="left", fill="both", expand=True)
        sb.config(command=box.yview)
        box.insert("1.0", "\n".join(lines))
        box.configure(state="disabled")
        tk.Label(win, text="\n".join(notes), bg=BG, fg=OK, font=(FONT, 10), justify="left",
                 anchor="w").pack(fill="x", padx=16, pady=8)
        bar = tk.Frame(win, bg=BG)
        bar.pack(fill="x", padx=16, pady=(0, 14))

        def finish(ok):
            win.destroy()
            if ok and on_ok:
                on_ok()

        def mk(text, ok, bg):
            return tk.Button(bar, text=text, command=lambda: finish(ok), bg=bg, fg=TEXT,
                             relief="flat", padx=14, pady=4)
        if on_ok:
            mk(self.s("dlg.ok"), True, ACCENT).pack(side="right", padx=(8, 0))
            mk(self.s("dlg.cancel"), False, CARD).pack(side="right")
        else:
            mk(self.s("dlg.close"), False, CARD).pack(side="right")
        try:
            win.grab_set()
        except tk.TclError:
            pass

    def _notes(self, backup):
        n = [self.s("dlg.nothing_deleted")]
        if backup:
            n.append(self.s("dlg.backup_first"))
        return n

    def _running_msg(self):
        return ("msg.running", {"name": core.launcher_name(self.env)})

    def _result(self, res, err, ok_pairs, bad_n):
        """Show the outcome of a background action."""
        if err is not None:
            self.say(("msg.error", {"err": str(err)}))
        elif res is None:
            self.say(self._running_msg())
        else:
            self.say(*ok_pairs)
            if bad_n:
                self.msgs.append(("msg.failed", {"n": bad_n}))

    # ----------------------------------------------------------- actions
    def act_repair(self):
        if self._guard():
            return
        edits = repair.plan_repairs(self.report, self.env)
        if not edits:
            self.say("msg.none")
            return self.draw_main()
        lines = []
        for f in sorted({e.file for e in edits}):
            lines.append(f)
            for e in edits:
                if e.file == f:
                    lines.append("    %s: %s  ->  %s" % (e.field, e.old, e.new))
        self.dialog("dlg.preview" if self.dry else "dlg.confirm", self.s("dlg.repair"), lines,
                    self._notes(True), None if self.dry else self._repair_apply)

    def _repair_apply(self):
        def job():
            if core.launcher_running(self.env):
                return None
            return repair.run_repair(self.env, self.report, True)
        self.run_bg(job, self._repair_done)

    def _repair_done(self, res, err):
        pairs = ()
        if res is not None:
            pairs = (("msg.done", {"n": len(res["updated"])}), ("msg.backup", {"path": res["backup"]}))
        self._result(res, err, pairs, len(res["failed"]) if res else 0)
        self._after_action(err, res)

    def act_quarantine(self):
        if self._guard():
            return
        ids = [f.id for f in self.report.findings if f.id in self.selected and f.cleanable]
        windows = self.env.is_windows
        final = select_clean(self.report, "all", ids, windows)[0] if ids else []
        final = [f for f in final
                 if not (f.category == "orphan" and core.is_referenced(f.path, self.report, windows))]
        if not final:
            self.say("msg.none")
            return self.draw_main()
        lines = ["%s  [%s]  %s\n    %s" % (f.title, f.category, format_gb(f.size_bytes, self.lang), f.path)
                 for f in final]
        lines += ["", "-> " + quarantine.quarantine_root(self.env)]
        self._pending_q = final
        self.dialog("dlg.preview" if self.dry else "dlg.confirm", self.s("dlg.quarantine"), lines,
                    self._notes(False), None if self.dry else self._quarantine_apply)

    def _quarantine_apply(self):
        final = list(self._pending_q)

        def job():
            if core.launcher_running(self.env):
                return None
            return quarantine.move_to_quarantine(self.env, final)
        self.run_bg(job, self._quarantine_done)

    def _quarantine_done(self, res, err):
        pairs = ()
        if res is not None:
            pairs = (("msg.done", {"n": len(res["moved"])}), ("msg.quarantine", {"path": res["quarantine"]}))
        self._result(res, err, pairs, len(res["failed"]) if res else 0)
        self._after_action(err, res)

    def act_restore_q(self, everything):
        if self.busy:
            return
        live = [e for _s, _j, e in self.q_entries if e.get("status") == "quarantined"]
        chosen = live if everything else [e for e in live if e.get("id") in self.selected]
        if not chosen:
            self.say("msg.none")
            return self.draw_main()
        lines = ["%s\n    -> %s" % (e.get("title", "?"), e.get("original_path", "")) for e in chosen]
        ids = [e["id"] for e in chosen]
        self.dialog("dlg.confirm", self.s("dlg.restore"), lines, [self.s("dlg.nothing_deleted")],
                    lambda: self._restore_q_apply(ids))

    def _restore_q_apply(self, ids):
        def job():
            if core.launcher_running(self.env):
                return None
            out = {"restored": [], "refused": []}
            for i in ids:
                r = quarantine.restore(self.env, i)
                out["restored"] += r["restored"]
                out["refused"] += r["refused"]
            return out
        self.run_bg(job, self._restore_q_done)

    def _restore_q_done(self, res, err):
        pairs = (("msg.done", {"n": len(res["restored"])}),) if res else ()
        self._result(res, err, pairs, len(res["refused"]) if res else 0)
        self.selected = set()
        self.load_quarantine()
        self._after_action(err, res)

    def act_restore_backup(self):
        if self.busy:
            return
        bdir = repair.find_backup(self.env, "latest")
        if not bdir:
            self.say("msg.none")
            return self.draw_main()
        try:
            plan = repair.run_restore(self.env, bdir, False)
        except (OSError, ValueError) as exc:
            self.say(("msg.error", {"err": str(exc)}))
            return self.draw_main()
        if not plan["items"]:
            self.say("msg.none")
            return self.draw_main()
        lines = ["%s\n    <- %s" % (i["original"], i["backup"]) for i in plan["items"]]
        self.dialog("dlg.preview" if self.dry else "dlg.confirm", self.s("dlg.backup_restore"), lines,
                    [self.s("dlg.nothing_deleted")],
                    None if self.dry else lambda: self._restore_b_apply(bdir))

    def _restore_b_apply(self, bdir):
        def job():
            if core.launcher_running(self.env):
                return None
            return repair.run_restore(self.env, bdir, True)
        self.run_bg(job, self._restore_b_done)

    def _restore_b_done(self, res, err):
        pairs = (("msg.done", {"n": len(res["restored"])}),) if res else ()
        self._result(res, err, pairs, len(res["skipped"]) if res else 0)
        self._after_action(err, res)


def _set_icon(root):
    """Use assets/icon.png as the window icon when it exists and Tk can load it."""
    try:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "assets", "icon.png")
        if os.path.isfile(path):
            img = tk.PhotoImage(file=path)
            root.iconphoto(True, img)
            root._edd_icon = img  # keep a reference so Tk does not drop it
    except Exception:
        pass


def run(env, lang):
    """Open the window. -> process exit code."""
    if not _load_tk():
        print(NO_TK_MESSAGE)
        return 1
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(NO_DISPLAY_MESSAGE.format(err=exc))
        return 1
    _set_icon(root)
    App(root, env, lang)
    root.mainloop()
    return 0
