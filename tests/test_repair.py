# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
import json
import os
import unittest
from unittest import mock

from epic_disk_doctor import core, jsonedit, repair
from base import TempCase, read, run_cli, tree_digest


class WindowsRepair(TempCase):
    def setUp(self):
        super().setUp()
        self.win()
        self.orig = {k: read(self.w[k]) for k in ("item_moved", "item_ok", "item_lost", "dat")}

    def apply(self, *extra):
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=False):
            return run_cli(["repair", "--apply"] + self.win_args(*extra))

    def test_dry_run_changes_nothing_and_prints_diffs(self):
        before = tree_digest(self.tmp)
        rc, out, _ = run_cli(["repair"] + self.win_args())
        self.assertEqual(rc, 0)
        self.assertEqual(before, tree_digest(self.tmp))
        self.assertFalse(os.path.exists(self.w["state"]))
        for field in ("InstallLocation", "ManifestLocation", "StagingLocation", "CompleteManifestPath"):
            self.assertIn(field, out)
        self.assertIn(self.w["moved_new"], out)
        self.assertIn("DRY RUN", out)

    def test_apply_exact_fields_and_bytes(self):
        rc, out, err = self.apply()
        self.assertEqual(rc, 0, err)
        old, new = self.w["moved_old"].encode(), self.w["moved_new"].encode()
        # byte-exact: only the old path text is replaced; BOM + CRLF + key order intact
        self.assertEqual(read(self.w["item_moved"]), self.orig["item_moved"].replace(old, new))
        self.assertTrue(read(self.w["item_moved"]).startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"\r\n", read(self.w["item_moved"]))
        self.assertEqual(read(self.w["dat"]), self.orig["dat"].replace(old, new))
        data = json.loads(read(self.w["item_moved"]).decode("utf-8-sig"))
        self.assertEqual(data["InstallLocation"], self.w["moved_new"])
        self.assertEqual(data["ManifestLocation"], self.w["moved_new"] + "/.egstore")
        self.assertEqual(data["StagingLocation"], self.w["moved_new"] + "/.egstore/bps")
        self.assertTrue(data["CompleteManifestPath"].startswith(self.w["moved_new"] + "/.egstore/"))
        # untouched files stay byte-identical
        self.assertEqual(read(self.w["item_ok"]), self.orig["item_ok"])
        self.assertEqual(read(self.w["item_lost"]), self.orig["item_lost"])

    def test_key_order_preserved(self):
        self.apply()
        before = json.loads(self.orig["item_moved"].decode("utf-8-sig"))
        after = json.loads(read(self.w["item_moved"]).decode("utf-8-sig"))
        self.assertEqual(list(before), list(after))
        changed = {k for k in before if before[k] != after[k]}
        self.assertEqual(changed, {"InstallLocation", "ManifestLocation", "StagingLocation",
                                   "CompleteManifestPath"})

    def test_backup_made_first_with_manifest_and_restore_returns_original_bytes(self):
        rc, out, _ = self.apply()
        self.assertEqual(rc, 0)
        root = os.path.join(self.w["state"], "backups")
        stamps = os.listdir(root)
        self.assertEqual(len(stamps), 1)
        bdir = os.path.join(root, stamps[0])
        with open(os.path.join(bdir, "manifest.json")) as fh:
            manifest = json.load(fh)
        originals = {e["original_path"]: e for e in manifest["files"]}
        self.assertEqual(set(originals), {self.w[k] for k in self.orig})  # EVERY record file
        for path, ent in originals.items():
            self.assertEqual(read(os.path.join(bdir, ent["backup_name"])), self.orig[
                [k for k in self.orig if self.w[k] == path][0]])
        self.assertIn("Backup written", out)
        # dry-run restore changes nothing
        before = tree_digest(self.tmp)
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=False):
            rc, out, _ = run_cli(["restore", "--backup", "latest"] + self.win_args())
        self.assertEqual(before, tree_digest(self.tmp))
        # real restore
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=False):
            rc, out, err = run_cli(["restore", "--backup", "latest", "--apply"] + self.win_args())
        self.assertEqual(rc, 0, err)
        for k, raw in self.orig.items():
            self.assertEqual(read(self.w[k]), raw, k)

    def test_restore_by_directory_path_and_checksum_guard(self):
        self.apply()
        root = os.path.join(self.w["state"], "backups")
        bdir = os.path.join(root, os.listdir(root)[0])
        victim = [n for n in os.listdir(bdir) if n.endswith("AAAA1111.item")][0]
        with open(os.path.join(bdir, victim), "ab") as fh:
            fh.write(b" tampered")
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=False):
            rc, _, err = run_cli(["restore", "--backup", bdir, "--apply"] + self.win_args())
        self.assertEqual(rc, 1)
        self.assertIn("checksum", err)
        self.assertNotEqual(read(self.w["item_moved"]), self.orig["item_moved"])  # not restored from tampered copy
        self.assertEqual(read(self.w["dat"]), self.orig["dat"])  # others restored

    def test_restore_refuses_non_record_targets(self):
        self.apply()
        root = os.path.join(self.w["state"], "backups")
        bdir = os.path.join(root, os.listdir(root)[0])
        mpath = os.path.join(bdir, "manifest.json")
        with open(mpath) as fh:
            manifest = json.load(fh)
        manifest["files"][0]["original_path"] = self.w["bait"][0]  # user.json
        with open(mpath, "w") as fh:
            json.dump(manifest, fh)
        before = read(self.w["bait"][0])
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=False):
            rc, _, err = run_cli(["restore", "--backup", bdir, "--apply"] + self.win_args())
        self.assertEqual(rc, 1)
        self.assertEqual(read(self.w["bait"][0]), before)

    def test_refuses_when_launcher_running(self):
        before = tree_digest(self.tmp)
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=True):
            rc, out, err = run_cli(["repair", "--apply"] + self.win_args())
        self.assertEqual(rc, 2)
        self.assertIn("running", err)
        self.assertEqual(before, tree_digest(self.tmp))

    def test_force_overrides_running_check(self):
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=True):
            rc, _, _ = run_cli(["repair", "--apply", "--force"] + self.win_args())
        self.assertEqual(rc, 0)
        self.assertNotEqual(read(self.w["item_moved"]), self.orig["item_moved"])

    def test_second_repair_is_a_noop(self):
        self.apply()
        rc, out, _ = run_cli(["repair"] + self.win_args())
        self.assertIn("Nothing to repair", out)

    def test_repair_json(self):
        rc, out, _ = run_cli(["repair", "--json"] + self.win_args())
        data = json.loads(out)
        self.assertFalse(data["apply"])
        self.assertEqual({e["field"] for e in data["edits"]},
                         {"InstallLocation", "ManifestLocation", "StagingLocation", "CompleteManifestPath"})
        self.assertTrue(all(e["old"] and e["new"] for e in data["edits"]))


class NoBomRepair(TempCase):
    def test_no_bom_stays_without_bom(self):
        self.win(moved_bom=False)
        self.assertFalse(read(self.w["item_moved"]).startswith(b"\xef\xbb\xbf"))
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=False):
            rc, _, _ = run_cli(["repair", "--apply"] + self.win_args())
        self.assertEqual(rc, 0)
        raw = read(self.w["item_moved"])
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        self.assertIn(self.w["moved_new"].encode(), raw)


class HeroicRepair(TempCase):
    def test_install_path_only(self):
        self.heroic()
        orig = read(self.h["installed"])
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=False):
            rc, out, err = run_cli(["repair", "--apply"] + self.heroic_args())
        self.assertEqual(rc, 0, err)
        new = read(self.h["installed"])
        self.assertEqual(new, orig.replace(self.h["moved_old"].encode(), self.h["moved_new"].encode()))
        data = json.loads(new)
        self.assertEqual(data["HeroicMoved"]["install_path"], self.h["moved_new"])
        self.assertEqual(data["HeroicOk"]["install_path"], self.h["ok"])
        # restore
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=False):
            rc, _, _ = run_cli(["restore", "--backup", "latest", "--apply"] + self.heroic_args())
        self.assertEqual(read(self.h["installed"]), orig)

    def test_heroic_running_refusal(self):
        self.heroic()
        orig = read(self.h["installed"])
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=True):
            rc, _, _ = run_cli(["repair", "--apply"] + self.heroic_args())
        self.assertEqual(rc, 2)
        self.assertEqual(read(self.h["installed"]), orig)


class Units(unittest.TestCase):
    def test_launcher_running_uses_injected_check(self):
        env = core.make_env(platform="linux", running_check=lambda p: p == "linux", environ={})
        self.assertTrue(core.launcher_running(env))

    def test_escaped_backslash_windows_paths_and_utf16(self):
        text = '{\r\n  "InstallLocation": "D:\\\\Games\\\\Foo",\r\n  "X": "keep"\r\n}\r\n'
        out = jsonedit.replace_strings(text, {("InstallLocation",): "E:\\Epic\\Foo"})
        self.assertEqual(out, text.replace("D:\\\\Games\\\\Foo", "E:\\\\Epic\\\\Foo"))
        for bom, codec in ((b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be")):
            raw = bom + text.encode(codec)
            e = repair.Edit("f.item", "a", "InstallLocation", ("InstallLocation",), "D:\\Games\\Foo", "E:\\Epic\\Foo")
            new = repair.apply_edits_to_bytes(raw, [e])
            self.assertTrue(new.startswith(bom))
            self.assertEqual(json.loads(core.decode_text(new)[0])["InstallLocation"], "E:\\Epic\\Foo")

    def test_path_style_follows_original_separators(self):
        self.assertEqual(core.path_style("C:/Old/Game", "D:\\New\\Game"), "D:/New/Game")
        self.assertEqual(core.path_style("C:\\Old\\Game", "D:/New/Game"), "D:\\New\\Game")

    def test_rebase_keeps_remainder_and_case_insensitive_windows(self):
        out = repair._rebase("C:/GAMES/Foo/.egstore/bps", "c:/games/foo", "D:\\Lib\\Foo", True)
        self.assertEqual(out, "D:/Lib/Foo/.egstore/bps")
        self.assertIsNone(repair._rebase("C:/other/place", "c:/games/foo", "D:\\Lib\\Foo", True))


if __name__ == "__main__":
    unittest.main()
