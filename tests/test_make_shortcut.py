"""
test_make_shortcut.py — the Desktop and Start-menu icons.

    python tests/test_make_shortcut.py

The icon is how the app gets opened, so the thing worth checking is where it goes: on a laptop
whose Desktop OneDrive has moved, %USERPROFILE%\\Desktop is a folder nobody sees. Nothing here
creates a shortcut.
"""

# Run straight from the shell, only tests/ is on the path; discovered from the repo root, only
# the root is. Put all three where imports can find them so both ways of running behave alike.
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "tools")]

import os
import unittest
from unittest import mock

import make_shortcut as ms


class TestWhereTheIconsGo(unittest.TestCase):
    def test_the_desktop_is_the_one_windows_reports(self):
        moved = Path("C:/Users/x/OneDrive/Desktop")
        with mock.patch.object(ms, "desktop_folder", return_value=moved), \
                mock.patch.dict(os.environ, {"APPDATA": "C:/Users/x/AppData/Roaming"}):
            got = list(ms.destinations())
        self.assertEqual(got[0], moved / ms.NAME)
        self.assertEqual(got[1], Path("C:/Users/x/AppData/Roaming/Microsoft/Windows/Start Menu/Programs")
                         / ms.NAME)

    def test_without_appdata_only_the_desktop_gets_one(self):
        env = {k: v for k, v in os.environ.items() if k != "APPDATA"}
        with mock.patch.object(ms, "desktop_folder", return_value=Path("D")), \
                mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(list(ms.destinations()), [Path("D") / ms.NAME])

    def test_the_desktop_folder_is_a_path_and_falls_back_when_windows_will_not_say(self):
        """Patching os.name would break pathlib itself on Windows; failing the call does not."""
        self.assertIsInstance(ms.desktop_folder(), Path)
        import ctypes
        refusing = mock.MagicMock()
        refusing.shell32.SHGetFolderPathW.return_value = 0x80004005      # E_FAIL
        with mock.patch.object(ctypes, "windll", refusing, create=True), \
                mock.patch.dict(os.environ, {"USERPROFILE": "C:/Users/x"}):
            self.assertEqual(ms.desktop_folder(), Path("C:/Users/x") / "Desktop")

    @unittest.skipUnless(os.name == "nt", "the shell call is Windows only")
    def test_the_desktop_is_the_folder_windows_reports_not_the_guess(self):
        """Reverting to %USERPROFILE%\\Desktop, or asking for the wrong folder, must fail here."""
        import ctypes
        asked = []

        def answer(hwnd, csidl, token, flags, buf):
            asked.append(csidl)
            buf.value = "C:\\Users\\x\\OneDrive\\Desktop"
            return 0
        shell = mock.MagicMock()
        shell.shell32.SHGetFolderPathW.side_effect = answer
        with mock.patch.object(ctypes, "windll", shell, create=True), \
                mock.patch.dict(os.environ, {"USERPROFILE": "C:/Users/x"}):
            got = ms.desktop_folder()
        self.assertEqual(got, Path("C:/Users/x/OneDrive/Desktop"))
        self.assertEqual(asked, [0x10])

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_on_windows_it_is_a_folder_that_exists(self):
        self.assertTrue(ms.desktop_folder().is_dir())


class TestTheTarget(unittest.TestCase):
    def test_the_packaged_app_is_preferred_over_run_bat(self):
        with mock.patch.object(ms, "EXE", ROOT / "README.md"):
            self.assertEqual(ms.target(), ROOT / "README.md")
        with mock.patch.object(ms, "EXE", ROOT / "no such.exe"):
            self.assertEqual(ms.target(), ms.BAT)

    def test_off_windows_it_makes_nothing(self):
        with mock.patch.object(ms.os, "name", "posix"), \
                mock.patch.object(ms, "make") as made:
            self.assertEqual(ms.main(), 1)
        made.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
