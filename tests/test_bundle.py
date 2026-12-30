"""test_bundle.py — when the built app counts as older than its code. Temp folders only."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import bundle


class TestIsStale(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for rel in ("app.py", "static/app.js", "static/img/icon.png", "docs/core.js", "i18n/strings.json",
                    "docs/index.html", "tools/update.py"):
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("x", encoding="utf-8")
        self.exe = self.root / "Baby Log.exe"
        self.exe.write_bytes(b"MZ")
        self.age(self.root.rglob("*"), 1000)          # everything older than the exe
        os.utime(self.exe, (2000, 2000))

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def age(paths, t):
        for p in paths:
            if p.is_file():
                os.utime(p, (t, t))

    def test_sources_are_what_the_exe_carries(self):
        rels = sorted(p.relative_to(self.root).as_posix() for p in bundle.sources(self.root))
        self.assertEqual(rels, ["app.py", "docs/core.js", "i18n/strings.json", "static/app.js",
                                "static/img/icon.png"])

    def test_a_current_exe_is_not_stale(self):
        self.assertFalse(bundle.is_stale(self.exe, self.root))

    def test_a_missing_exe_is_stale(self):
        self.assertTrue(bundle.is_stale(self.root / "nothing.exe", self.root))

    def test_any_newer_source_makes_it_stale(self):
        for rel in ("app.py", "static/img/icon.png", "docs/core.js", "i18n/strings.json"):
            with self.subTest(rel=rel):
                os.utime(self.root / rel, (3000, 3000))
                self.assertTrue(bundle.is_stale(self.exe, self.root))
                os.utime(self.root / rel, (1000, 1000))

    def test_a_file_saved_during_the_build_makes_it_stale(self):
        # Build begins at 1500, app.js is saved at 1800, the exe is written at 2000 without it.
        os.utime(self.root / "static" / "app.js", (1800, 1800))
        self.assertFalse(bundle.is_stale(self.exe, self.root))      # dated by when it was written
        bundle.mark_built(self.exe, 1500)
        self.assertTrue(bundle.is_stale(self.exe, self.root))

    def test_a_build_nothing_changed_during_stays_current(self):
        bundle.mark_built(self.exe, 1500)
        self.assertFalse(bundle.is_stale(self.exe, self.root))

    def test_fresh_env_drops_only_pyinstallers_notes(self):
        env = {"PATH": "C:\\x", "_PYI_ARCHIVE_FILE": "E:\\Baby Log.exe", "_pyi_application_home_dir": "t",
               "_PYI_PARENT_PROCESS_LEVEL": "1", "PYI_NOT_OURS": "kept", "APPDATA": "a"}
        self.assertEqual(bundle.fresh_env(env), {"PATH": "C:\\x", "PYI_NOT_OURS": "kept", "APPDATA": "a"})
        self.assertIn("PATH", {k.upper() for k in bundle.fresh_env()})

    def test_files_the_exe_does_not_carry_do_not_count(self):
        for rel in ("docs/index.html", "tools/update.py"):
            os.utime(self.root / rel, (3000, 3000))
        self.assertFalse(bundle.is_stale(self.exe, self.root))


if __name__ == "__main__":
    unittest.main()
