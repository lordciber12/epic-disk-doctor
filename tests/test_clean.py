# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
import json
import os
import unittest
from unittest import mock

from base import TempCase, read, run_cli, tree_digest


class CleanWindows(TempCase):
    def setUp(self):
        super().setUp()
        self.win()
        self.saved = self.w["saved"]
        self.webcache = os.path.join(self.saved, "webcache_4430")

    def clean(self, *extra, running=False):
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=running):
            return run_cli(["clean"] + self.win_args(*extra))

    def test_dry_run_changes_nothing(self):
        before = tree_digest(self.tmp)
        rc, out, _ = self.clean()
        self.assertEqual(rc, 0)
        self.assertEqual(before, tree_digest(self.tmp))
        self.assertIn("DRY RUN", out)
        self.assertFalse(os.path.exists(self.w["state"]))

    def test_apply_moves_caches_to_quarantine_and_keeps_data(self):
        rc, out, err = self.clean("--apply")
        self.assertEqual(rc, 0, err)
        self.assertFalse(os.path.exists(self.webcache))
        self.assertTrue(os.path.isdir(self.w["orphan"]))      # orphans untouched by default
        self.assertTrue(os.path.isdir(self.w["ok"]))
        qroot = os.path.join(self.w["state"], "quarantine")
        session = os.path.join(qroot, os.listdir(qroot)[0])
        with open(os.path.join(session, "quarantine.json")) as fh:
            journal = json.load(fh)
        originals = {e["original_path"] for e in journal["entries"]}
        self.assertIn(self.webcache, originals)
        total = 0
        for e in journal["entries"]:
            stored = os.path.join(session, e["stored"])
            self.assertTrue(os.path.exists(stored))
            total += e["size_bytes"]
        self.assertEqual(total, 8 * 1024 + 4 + 2 * 1024 + 3 * 1024 + 1024)
        # data moved, not lost: the cookie bait file still exists inside quarantine
        stored_web = [e for e in journal["entries"] if e["original_path"] == self.webcache][0]["stored"]
        self.assertTrue(os.path.isfile(os.path.join(session, stored_web, "data.bin")))

    def test_all_does_not_move_orphans_without_explicit_flag(self):
        rc, out, err = self.clean("--apply", "--only", "all")
        self.assertTrue(os.path.isdir(self.w["orphan"]))
        self.assertIn("--only orphans", err)

    def test_only_orphans_moves_orphan_and_nothing_else(self):
        rc, out, err = self.clean("--apply", "--only", "orphans")
        self.assertEqual(rc, 0, err)
        self.assertFalse(os.path.exists(self.w["orphan"]))
        self.assertTrue(os.path.isdir(self.webcache))
        self.assertTrue(os.path.isdir(self.w["moved_new"]))
        self.assertTrue(os.path.isdir(self.w["ok"]))

    def test_orphans_refused_while_running_even_with_force(self):
        rc, out, err = self.clean("--apply", "--only", "orphans", "--force", running=True)
        self.assertEqual(rc, 2)
        self.assertTrue(os.path.isdir(self.w["orphan"]))

    def test_caches_refused_while_running_unless_force(self):
        rc, out, err = self.clean("--apply", running=True)
        self.assertEqual(rc, 2)
        self.assertIn("running", err)
        self.assertTrue(os.path.isdir(self.webcache))
        rc, out, err = self.clean("--apply", "--force", running=True)
        self.assertEqual(rc, 0, err)
        self.assertFalse(os.path.exists(self.webcache))

    def test_item_selection(self):
        rc, out, _ = run_cli(["clean", "--json"] + self.win_args())
        items = {os.path.basename(f["path"]): f["id"] for f in json.loads(out)["selected"]}
        rc, out, err = self.clean("--apply", "--item", items["Logs"])
        self.assertEqual(rc, 0, err)
        self.assertFalse(os.path.exists(os.path.join(self.saved, "Logs")))
        self.assertTrue(os.path.isdir(self.webcache))
        self.assertTrue(os.path.isdir(os.path.join(self.saved, "Crashes")))

    def test_unknown_item_rejected(self):
        rc, out, err = self.clean("--apply", "--item", "cache-deadbeef")
        self.assertEqual(rc, 2)
        self.assertTrue(os.path.isdir(self.webcache))

    def test_moved_and_missing_records_never_cleanable(self):
        rc, out, _ = run_cli(["clean", "--json", "--only", "all"] + self.win_args())
        cats = {f["category"] for f in json.loads(out)["selected"]}
        self.assertEqual(cats, {"cache", "orphan"})

    def test_custom_quarantine_path_and_json(self):
        qpath = os.path.join(self.tmp, "myq")
        rc, out, _ = self.clean("--apply", "--json", "--quarantine", qpath)
        data = json.loads(out)
        self.assertTrue(data["apply"])
        self.assertTrue(data["moved"])
        self.assertTrue(os.path.isdir(qpath))

    def test_quarantine_list_and_restore_roundtrip(self):
        digest_before = tree_digest(self.saved)
        self.clean("--apply")
        rc, out, _ = run_cli(["quarantine", "list"] + self.win_args())
        self.assertEqual(rc, 0)
        self.assertIn(self.webcache, out)
        rc, out, _ = run_cli(["quarantine", "list", "--json"] + self.win_args())
        entries = json.loads(out)["entries"]
        self.assertEqual(len(entries), 4)
        rc, out, err = run_cli(["quarantine", "restore", "all"] + self.win_args())
        self.assertEqual(rc, 0, err)
        self.assertEqual(digest_before, tree_digest(self.saved))
        rc, out, _ = run_cli(["quarantine", "list", "--json"] + self.win_args())
        self.assertTrue(all(e["status"] == "restored" for e in json.loads(out)["entries"]))

    def test_restore_single_id(self):
        self.clean("--apply")
        _, out, _ = run_cli(["quarantine", "list", "--json"] + self.win_args())
        entry = [e for e in json.loads(out)["entries"] if e["original_path"] == self.webcache][0]
        rc, _, err = run_cli(["quarantine", "restore", entry["id"]] + self.win_args())
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.isdir(self.webcache))
        self.assertFalse(os.path.exists(os.path.join(self.saved, "Logs")))

    def test_restore_refuses_to_overwrite(self):
        self.clean("--apply")
        os.makedirs(self.webcache)
        marker = os.path.join(self.webcache, "new-file")
        with open(marker, "w") as fh:
            fh.write("keep me")
        rc, out, err = run_cli(["quarantine", "restore", "all"] + self.win_args())
        self.assertEqual(rc, 1)
        self.assertIn("already exists", err)
        with open(marker) as fh:
            self.assertEqual(fh.read(), "keep me")
        self.assertFalse(os.path.exists(os.path.join(self.webcache, "data.bin")))
        # the other items were still restored
        self.assertTrue(os.path.isdir(os.path.join(self.saved, "Logs")))

    def test_restore_unknown_id(self):
        rc, _, err = run_cli(["quarantine", "restore", "nope"] + self.win_args())
        self.assertEqual(rc, 1)

    def test_no_purge_command_exists(self):
        with self.assertRaises(SystemExit):
            run_cli(["quarantine", "purge"])


class CleanHeroic(TempCase):
    def test_wine_prefix_never_selected_and_old_logs_only(self):
        self.heroic()
        rc, out, _ = run_cli(["clean", "--json", "--only", "all"] + self.heroic_args())
        sel = json.loads(out)["selected"]
        paths = [f["path"] for f in sel]
        self.assertFalse(any("Prefixes" in p for p in paths))
        self.assertFalse(any(p.endswith("fresh.log") for p in paths))
        self.assertTrue(any(p.endswith("old-big.log") for p in paths))

    def test_heroic_orphan_move_and_restore(self):
        self.heroic()
        with mock.patch("epic_disk_doctor.core.launcher_running", return_value=False):
            rc, _, err = run_cli(["clean", "--apply", "--only", "orphans"] + self.heroic_args())
        self.assertEqual(rc, 0, err)
        self.assertFalse(os.path.exists(self.h["orphan"]))
        rc, _, err = run_cli(["quarantine", "restore", "all"] + self.heroic_args())
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.isdir(os.path.join(self.h["orphan"], ".egstore")))


if __name__ == "__main__":
    unittest.main()
