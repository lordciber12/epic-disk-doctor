# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
import contextlib
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest

from epic_disk_doctor import cli
import fakes


def run_cli(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main(list(args))
    return rc, out.getvalue(), err.getvalue()


def tree_digest(root):
    """Hash of every path + file content below root (to prove 'nothing changed')."""
    h = hashlib.sha256()
    for dirpath, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files) + dirs:
            p = os.path.join(dirpath, name)
            h.update(os.path.relpath(p, root).encode())
            if os.path.isfile(p):
                with open(p, "rb") as fh:
                    h.update(fh.read())
    return h.hexdigest()


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


class TempCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="edd-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def win(self, **kw):
        self.w = fakes.build_windows(os.path.join(self.tmp, "win"), **kw)
        return self.w

    def heroic(self, **kw):
        self.h = fakes.build_heroic(os.path.join(self.tmp, "lin"), **kw)
        return self.h

    def win_args(self, *extra, **kw):
        w = self.w
        return ["--platform", "windows", "--programdata", w["programdata"],
                "--localappdata", w["localappdata"], "--home", w["home"],
                "--state-dir", w["state"], "--library-root", w["library"],
                "--lang", "en"] + list(extra)

    def heroic_args(self, *extra):
        h = self.h
        return ["--platform", "linux", "--heroic-config", h["cfg"], "--home", h["home"],
                "--state-dir", h["state"], "--library-root", h["disk2"], "--lang", "en"] + list(extra)

    def scan_json(self, args):
        rc, out, _ = run_cli(["scan", "--json"] + args)
        self.assertEqual(rc, 0)
        return json.loads(out)

    @staticmethod
    def by_cat(data, cat):
        return [f for f in data["findings"] if f["category"] == cat]
