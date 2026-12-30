# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
import ast
import os
import unittest

import fakes  # noqa: F401  (puts the package on the path like the other tests)
from base import TempCase
from epic_disk_doctor import core, ui_model as m

PKG = os.path.dirname(os.path.abspath(m.__file__))


class Math(unittest.TestCase):
    def test_ease_out_cubic(self):
        self.assertEqual(m.ease_out_cubic(0), 0)
        self.assertEqual(m.ease_out_cubic(1), 1)
        self.assertEqual(m.ease_out_cubic(-5), 0)
        self.assertEqual(m.ease_out_cubic(7), 1)
        self.assertAlmostEqual(m.ease_out_cubic(0.5), 0.875)
        vals = [m.ease_out_cubic(i / 20.0) for i in range(21)]
        self.assertEqual(vals, sorted(vals))

    def test_bar_width(self):
        self.assertEqual(m.bar_width(50, 100, 200), 100)
        self.assertEqual(m.bar_width(100, 100, 200), 200)
        self.assertEqual(m.bar_width(500, 100, 200), 200)
        self.assertEqual(m.bar_width(0, 100, 200), 0)
        self.assertEqual(m.bar_width(5, 0, 200), 0)
        self.assertEqual(m.bar_width(-1, 100, 200), 0)
        self.assertEqual(m.bar_width(1, 1000000, 200), 2)  # stays visible

    def test_format_gb(self):
        self.assertEqual(m.format_gb(int(1.5 * m.GB), "en"), "1.50 GB")
        self.assertEqual(m.format_gb(int(1.5 * m.GB), "es"), "1,50 GB")
        self.assertEqual(m.format_gb(0), "0.00 GB")
        self.assertEqual(m.format_gb(-10), "0.00 GB")

    def test_count_up(self):
        self.assertEqual(m.count_up(10, 0), 0)
        self.assertEqual(m.count_up(10, 1), 10)
        self.assertEqual(m.count_up(10, 3), 10)
        self.assertTrue(0 < m.count_up(10, 0.3) < 10)

    def test_palette(self):
        self.assertEqual((m.BG, m.CARD, m.ACCENT, m.ACCENT2), ("#0f1220", "#181c30", "#7c5cff", "#22d3ee"))
        self.assertEqual((m.OK, m.WARN, m.BAD, m.TEXT), ("#34d399", "#fbbf24", "#f87171", "#e6e8f2"))

    def test_strings_in_both_languages(self):
        self.assertEqual(set(m.UI_STRINGS["en"]), set(m.UI_STRINGS["es"]))
        self.assertEqual(m.ui("es", "nav.summary"), "Resumen")
        self.assertEqual(m.ui("en", "msg.done", n=3), "Done: 3 item(s).")
        self.assertEqual(m.ui("en", "no.such.key"), "no.such.key")

    def test_no_tkinter_import(self):
        with open(os.path.join(PKG, "ui_model.py"), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self.assertFalse(any(a.name.startswith("tkinter") for a in node.names))
            if isinstance(node, ast.ImportFrom):
                self.assertFalse((node.module or "").startswith("tkinter"))


class Model(TempCase):
    def test_rows_and_summary_windows(self):
        self.win()
        env = core.make_env(platform="windows", programdata=self.w["programdata"],
                            localappdata=self.w["localappdata"], home=self.w["home"],
                            state_dir=self.w["state"], library_roots=[self.w["library"]])
        report = core.scan(env)
        rows = m.build_rows(report)
        self.assertTrue(rows)
        for r in rows:
            self.assertEqual(set(["title", "status", "gb", "bytes", "path"]) - set(r), set())
            self.assertIn(r["status"], ("ok", "moved", "broken", "orphan", "cache"))
            self.assertEqual(r["gb"], round(r["bytes"] / m.GB, 3))
        statuses = {r["status"] for r in rows}
        self.assertIn("moved", statuses)
        self.assertIn("orphan", statuses)
        sm = m.summary(report)
        self.assertEqual(sm["total_bytes"], sum(f.size_bytes for f in report.findings))
        self.assertEqual(sm["reclaimable_bytes"], sum(f.size_bytes for f in report.findings if f.cleanable))
        self.assertEqual(sm["counts"]["moved"], sum(1 for r in rows if r["status"] == "moved"))
        self.assertEqual(sm["max_bytes"], max(r["bytes"] for r in rows))

    def test_empty_report(self):
        sm = m.summary(core.Report(platform="linux"))
        self.assertEqual((sm["total_bytes"], sm["games"], sm["problems"], sm["max_bytes"]), (0, 0, 0, 0))
        self.assertEqual(m.build_rows(core.Report(platform="linux")), [])


if __name__ == "__main__":
    unittest.main()
