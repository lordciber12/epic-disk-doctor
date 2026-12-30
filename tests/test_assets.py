# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
import os
import struct
import unittest
import xml.dom.minidom

import fakes  # noqa: F401  (puts the package on the path like the other tests)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
SVGS = ("logo.svg", "logo-wordmark.svg", "mockup-summary.svg", "mockup-games.svg", "mockup-clean.svg")


class Assets(unittest.TestCase):
    def test_svgs_exist_and_parse(self):
        for name in SVGS:
            path = os.path.join(ASSETS, name)
            self.assertTrue(os.path.isfile(path), name)
            doc = xml.dom.minidom.parse(path)
            self.assertEqual(doc.documentElement.tagName, "svg", name)

    def test_mockups_have_disclaimer(self):
        for name in SVGS[2:]:
            with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
                self.assertIn("not a real screenshot", f.read(), name)

    def test_wordmark_text(self):
        with open(os.path.join(ASSETS, "logo-wordmark.svg"), encoding="utf-8") as f:
            self.assertIn("Epic Disk", f.read())

    def test_icon_png_header(self):
        path = os.path.join(ASSETS, "icon.png")
        self.assertTrue(os.path.isfile(path))
        with open(path, "rb") as f:
            data = f.read()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(data[12:16], b"IHDR")
        width, height = struct.unpack(">II", data[16:24])
        self.assertEqual((width, height), (256, 256))
        self.assertTrue(data.endswith(b"IEND\xaeB`\x82"))


if __name__ == "__main__":
    unittest.main()
