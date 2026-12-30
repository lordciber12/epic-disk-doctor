# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
import json
import os
import shutil
import unittest

from epic_disk_doctor import core, fsutil
from base import TempCase, run_cli


class WindowsScan(TempCase):
    def setUp(self):
        super().setUp()
        self.win()

    def test_moved_game_detected(self):
        data = self.scan_json(self.win_args())
        moved = self.by_cat(data, "moved")
        self.assertEqual(len(moved), 1)  # item + dat records grouped into one finding
        self.assertEqual(moved[0]["path"], self.w["moved_new"])
        self.assertEqual(moved[0]["extra"]["old_path"], self.w["moved_old"])
        self.assertEqual(len(moved[0]["extra"]["record_files"]), 2)
        self.assertEqual(moved[0]["size_bytes"], 10 * 1024 + len(b"FAKE-MANIFEST"))

    def test_missing_game_not_found(self):
        data = self.scan_json(self.win_args())
        missing = self.by_cat(data, "missing")
        self.assertEqual([m["title"] for m in missing], ["Lost Game"])

    def test_healthy_game_is_not_reported_broken(self):
        data = self.scan_json(self.win_args())
        titles = [f["title"] for f in data["findings"] if f["category"] in ("moved", "missing")]
        self.assertNotIn("Healthy Game", titles)

    def test_orphan_detected_and_referenced_not(self):
        data = self.scan_json(self.win_args())
        orphans = self.by_cat(data, "orphan")
        self.assertEqual([o["path"] for o in orphans], [self.w["orphan"]])
        self.assertTrue(orphans[0]["cleanable"])

    def test_cache_sizes(self):
        data = self.scan_json(self.win_args())
        sizes = {f["path"]: f["size_bytes"] for f in self.by_cat(data, "cache")}
        saved = self.w["saved"]
        self.assertEqual(sizes[os.path.join(saved, "webcache_4430")], 8 * 1024 + 4)  # +Cookies bait
        self.assertEqual(sizes[os.path.join(saved, "Logs")], 2 * 1024)
        self.assertEqual(sizes[os.path.join(saved, "Crashes")], 3 * 1024)
        bps = os.path.join(self.w["ok"], ".egstore", "bps")
        self.assertEqual(sizes[bps], 1024)

    def test_sorted_by_size_descending(self):
        data = self.scan_json(self.win_args())
        sizes = [f["size_bytes"] for f in data["findings"]]
        self.assertEqual(sizes, sorted(sizes, reverse=True))

    def test_table_output_and_languages(self):
        rc, out, _ = run_cli(["scan"] + self.win_args())
        self.assertEqual(rc, 0)
        self.assertIn("moved: found at", out)
        self.assertIn("GB", out)
        args = self.win_args()
        args[args.index("--lang") + 1] = "es"
        rc, out, _ = run_cli(["scan"] + args)
        self.assertIn("movido: encontrado en", out)

    def test_json_output_shape(self):
        data = self.scan_json(self.win_args())
        for key in ("tool", "platform", "records", "findings", "total_gb", "record_files"):
            self.assertIn(key, data)
        for f in data["findings"]:
            for key in ("id", "category", "title", "path", "size_bytes", "size_gb", "cleanable"):
                self.assertIn(key, f)

    def test_scan_is_read_only(self):
        from base import tree_digest
        before = tree_digest(self.tmp)
        run_cli(["scan"] + self.win_args())
        self.assertEqual(before, tree_digest(self.tmp))

    def test_no_records_warns(self):
        rc, out, err = run_cli(["scan", "--platform", "windows", "--programdata",
                                os.path.join(self.tmp, "nothing"), "--localappdata",
                                os.path.join(self.tmp, "nothing"), "--home", self.tmp, "--lang", "en"])
        self.assertEqual(rc, 0)
        self.assertIn("no launcher records", err)


class HeroicScan(TempCase):
    def setUp(self):
        super().setUp()
        self.heroic()

    def test_moved_found_by_guid(self):
        data = self.scan_json(self.heroic_args())
        moved = self.by_cat(data, "moved")
        self.assertEqual([m["path"] for m in moved], [self.h["moved_new"]])

    def test_old_logs_and_cache_only(self):
        data = self.scan_json(self.heroic_args())
        caches = {os.path.basename(f["path"]): f["size_bytes"] for f in self.by_cat(data, "cache")}
        self.assertIn("old-heroic.log", caches)
        self.assertEqual(caches["old-big.log"], 7 * 1024)
        self.assertNotIn("fresh.log", caches)
        self.assertEqual(caches["Cache"], 4 * 1024)

    def test_wine_prefix_informational_only(self):
        data = self.scan_json(self.heroic_args())
        info = self.by_cat(data, "info")
        self.assertEqual(len(info), 1)
        self.assertFalse(info[0]["cleanable"])
        self.assertEqual(info[0]["size_bytes"], 20 * 1024)

    def test_orphan(self):
        data = self.scan_json(self.heroic_args())
        self.assertEqual([o["path"] for o in self.by_cat(data, "orphan")], [self.h["orphan"]])

    def test_xdg_config_home_honoured(self):
        xdg = os.path.join(self.tmp, "xdgcfg")
        shutil.copytree(self.h["cfg"], os.path.join(xdg, "heroic"))
        env = core.make_env(platform="linux", home=self.h["home"], state_dir=self.h["state"],
                            environ={"XDG_CONFIG_HOME": xdg})
        files = core.heroic_installed_files(env)
        self.assertEqual(files[0][0], os.path.join(xdg, "heroic", "legendaryConfig", "legendary", "installed.json"))

    def test_heroic_config_accepts_installed_json_path(self):
        env = core.make_env(platform="linux", home=self.h["home"], state_dir=self.h["state"],
                            heroic_configs=[self.h["installed"]], environ={})
        files = core.heroic_installed_files(env)
        self.assertEqual(files[0], (self.h["installed"], self.h["cfg"]))

    def test_flatpak_default_location(self):
        home = os.path.join(self.tmp, "fphome")
        flat = os.path.join(home, ".var", "app", "com.heroicgameslauncher.hgl", "config", "heroic")
        shutil.copytree(self.h["cfg"], flat)
        env = core.make_env(platform="linux", home=home, environ={})
        self.assertEqual(len(core.heroic_installed_files(env)), 1)


class SizeWalker(TempCase):
    def test_symlinks_not_followed_and_errors_tolerated(self):
        big = os.path.join(self.tmp, "big")
        os.makedirs(big)
        with open(os.path.join(big, "f"), "wb") as fh:
            fh.truncate(5000)
        target = os.path.join(self.tmp, "t")
        os.makedirs(target)
        with open(os.path.join(target, "a"), "wb") as fh:
            fh.truncate(100)
        try:
            os.symlink(big, os.path.join(target, "link"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.assertEqual(fsutil.dir_size(target), 100)
        self.assertEqual(fsutil.dir_size(os.path.join(self.tmp, "does-not-exist")), 0)


if __name__ == "__main__":
    unittest.main()
