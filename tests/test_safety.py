# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
import ast
import builtins
import contextlib
import io
import json
import os
import re
import unittest
from unittest import mock

import fakes
from base import TempCase, read, run_cli
from epic_disk_doctor import core, i18n

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "epic_disk_doctor")
HEADER = "# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT"
BAIT_NAMES = {"user.json", "gameusersettings.ini", "tokens.json", "cookies", "config.json"}


def package_files():
    for name in sorted(os.listdir(PKG)):
        if name.endswith(".py"):
            yield os.path.join(PKG, name)


class CredentialSafety(TempCase):
    @contextlib.contextmanager
    def run_everything(self, opened):
        real_open, real_io_open, real_os_open = builtins.open, io.open, os.open

        def rec(path):
            if isinstance(path, (str, bytes, os.PathLike)):
                opened.append(os.fsdecode(path))

        def spy_open(path, *a, **k):
            rec(path)
            return real_open(path, *a, **k)

        def spy_io_open(path, *a, **k):
            rec(path)
            return real_io_open(path, *a, **k)

        def spy_os_open(path, *a, **k):
            rec(path)
            return real_os_open(path, *a, **k)

        with mock.patch("builtins.open", spy_open), mock.patch("io.open", spy_io_open), \
                mock.patch("os.open", spy_os_open), \
                mock.patch("epic_disk_doctor.core.launcher_running", return_value=False):
            yield

    def test_windows_flow_never_opens_credential_files(self):
        self.win()
        opened = []
        with self.run_everything(opened):
            run_cli(["scan"] + self.win_args())
            run_cli(["scan", "--json"] + self.win_args())
            run_cli(["repair", "--apply"] + self.win_args())
            run_cli(["restore", "--backup", "latest", "--apply"] + self.win_args())
            run_cli(["clean", "--apply", "--only", "all"] + self.win_args())
            run_cli(["clean", "--apply", "--only", "orphans"] + self.win_args())
            run_cli(["quarantine", "list"] + self.win_args())
            run_cli(["quarantine", "restore", "all"] + self.win_args())
        self.assertTrue(any(p.endswith(".item") for p in opened), "spy harness did not see opens")
        bad = [p for p in opened if os.path.basename(p).lower() in BAIT_NAMES]
        self.assertEqual(bad, [])
        for p in self.w["bait"]:
            self.assertFalse(any(o == p for o in opened))

    def test_heroic_flow_never_opens_credential_files(self):
        self.heroic()
        opened = []
        with self.run_everything(opened):
            run_cli(["scan"] + self.heroic_args())
            run_cli(["repair", "--apply"] + self.heroic_args())
            run_cli(["clean", "--apply", "--only", "all"] + self.heroic_args())
            run_cli(["quarantine", "restore", "all"] + self.heroic_args())
        self.assertTrue(any(p.endswith("installed.json") for p in opened))
        bad = [p for p in opened if os.path.basename(p).lower() in BAIT_NAMES]
        self.assertEqual(bad, [])

    def test_reader_refuses_credential_and_unknown_names(self):
        for name in ("user.json", "GameUserSettings.ini", "tokens.json", "auth.json",
                     "config.json", "Cookies", "notes.txt", "secrets.item.bak"):
            path = os.path.join(self.tmp, name)
            with open(path, "w") as fh:
                fh.write("{}")
            with self.assertRaises(PermissionError, msg=name):
                core.read_record_bytes(path)

    def test_allowlist_accepts_record_names(self):
        for name in ("ABC.item", "LauncherInstalled.dat", "installed.json"):
            self.assertTrue(core.is_allowed_record_name(name))

    def test_orphan_referenced_by_record_is_not_orphan(self):
        self.win()
        raw = read(self.w["item_lost"]).replace(self.w["moved_old"].replace("Moved Game", "Lost Game").encode(),
                                                 self.w["orphan"].encode())
        with open(self.w["item_lost"], "wb") as fh:
            fh.write(raw)
        data = self.scan_json(self.win_args())
        self.assertEqual(self.by_cat(data, "orphan"), [])


class SourceGreps(unittest.TestCase):
    DELETE_RE = re.compile(r"os\.remove|os\.unlink|\.unlink\s*\(|rmtree|os\.rmdir|\.rmdir\s*\(|removedirs")
    BANNED_MODULES = {"socket", "urllib", "http", "ftplib", "smtplib", "ssl", "requests",
                      "xmlrpc", "telnetlib", "asyncio", "webbrowser", "urllib3", "poplib", "imaplib"}

    def test_no_delete_calls_except_own_temp_cleanup(self):
        offenders = []
        for path in package_files():
            with open(path, encoding="utf-8") as fh:
                for n, line in enumerate(fh, 1):
                    if self.DELETE_RE.search(line):
                        whitelisted = ("TEMP-CLEANUP" in line and os.path.basename(path) == "fsutil.py")
                        if not whitelisted:
                            offenders.append("%s:%d: %s" % (os.path.basename(path), n, line.strip()))
        self.assertEqual(offenders, [])

    def test_whitelist_is_a_single_line(self):
        count = 0
        for path in package_files():
            with open(path, encoding="utf-8") as fh:
                count += sum(1 for line in fh if self.DELETE_RE.search(line))
        self.assertEqual(count, 1)

    def test_no_network_imports(self):
        offenders = []
        for path in package_files():
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                for name in names:
                    if name.split(".")[0] in self.BANNED_MODULES:
                        offenders.append((os.path.basename(path), name))
        self.assertEqual(offenders, [])

    def test_only_expected_stdlib_modules(self):
        allowed = set(__import__("sys").stdlib_module_names) if hasattr(__import__("sys"), "stdlib_module_names") else None
        for path in package_files():
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    mod = node.module.split(".")[0]
                    if allowed is not None:
                        self.assertIn(mod, allowed, path)

    def test_every_source_file_has_copyright_header(self):
        files = list(package_files())
        for sub in ("tests",):
            d = os.path.join(ROOT, sub)
            files += [os.path.join(d, n) for n in os.listdir(d) if n.endswith(".py")]
        for path in files:
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(fh.readline().strip(), HEADER, path)

    def test_license_holder(self):
        with open(os.path.join(ROOT, "LICENSE"), encoding="utf-8") as fh:
            self.assertIn("Copyright (c) 2026 Anthony Atencio (Elementx Corporation)", fh.read())

    def test_nothing_under_dot_github(self):
        self.assertFalse(os.path.exists(os.path.join(ROOT, ".github")))


class I18n(unittest.TestCase):
    def test_same_keys_in_both_languages(self):
        self.assertEqual(set(i18n.STRINGS["en"]), set(i18n.STRINGS["es"]))

    def test_detect_lang(self):
        self.assertEqual(i18n.detect_lang({"LANG": "es_ES.UTF-8"}), "es")
        self.assertEqual(i18n.detect_lang({"LANG": "en_US.UTF-8"}), "en")
        self.assertEqual(i18n.detect_lang({}), "en")

    def test_placeholders_match(self):
        fmt = re.compile(r"\{(\w+)\}")
        for key in i18n.STRINGS["en"]:
            self.assertEqual(set(fmt.findall(i18n.STRINGS["en"][key])),
                             set(fmt.findall(i18n.STRINGS["es"][key])), key)


if __name__ == "__main__":
    unittest.main()
