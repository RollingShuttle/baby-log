"""
test_install.py — the one-time install on another computer.

    python tests/test_install.py

install.py runs once, on a machine that is not this one, by someone who will only see what it
prints. What matters: the steps run in order, the first failure stops everything after it (no
build without a config, no "Done." over a failure), a re-run skips what is done, and nothing
real is built, installed, linked or opened by these tests.
"""

# Run straight from the shell, only tests/ is on the path; discovered from the repo root, only
# the root is. Put all three where imports can find them so both ways of running behave alike.
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "tools")]

import contextlib
import io
import unittest
from unittest import mock

import install


class Recorder:
    """Every outside effect install.main() can have, replaced, in the order they happened."""

    def __init__(self, *, git=True, config=0, libs=True, stale=True, stops=True, builds=True,
                 icons=0, opens=True):
        self.calls = []
        self.git, self.config, self.libs, self.stale = git, config, libs, stale
        self.stops, self.builds, self.icons, self.opens = stops, builds, icons, opens

    def _log(self, name, result):
        self.calls.append(name)
        return result

    def patches(self):
        return [
            mock.patch.object(install.os, "name", "nt"),
            mock.patch.object(install.update, "run",
                              side_effect=lambda args, **kw: self._log("git", (self.git, ""))),
            mock.patch.object(install.setup_machine, "main",
                              side_effect=lambda argv, next_steps=True: self._log(
                                  ("config", tuple(argv), next_steps), self.config)),
            mock.patch.object(install.update, "install_requirements",
                              side_effect=lambda: self._log("libs", self.libs)),
            mock.patch.object(install.update, "exe_is_stale",
                              side_effect=lambda: self._log("stale?", self.stale)),
            mock.patch.object(install.update, "stop_app",
                              side_effect=lambda: self._log("stop", self.stops)),
            mock.patch.object(install.update, "rebuild",
                              side_effect=lambda: self._log("build", self.builds)),
            mock.patch.object(install.make_shortcut, "main",
                              side_effect=lambda: self._log("icons", self.icons)),
            mock.patch.object(install, "open_app",
                              side_effect=lambda: self._log("open", self.opens)),
        ]

    def run(self):
        out = io.StringIO()
        with contextlib.ExitStack() as stack:
            for p in self.patches():
                stack.enter_context(p)
            with contextlib.redirect_stdout(out):
                code = install.main()
        self.output = out.getvalue()
        return code


CONFIG = ("config", (), False)


class TestTheSteps(unittest.TestCase):
    def test_a_fresh_machine_goes_through_every_step_in_order(self):
        r = Recorder()
        self.assertEqual(r.run(), 0)
        self.assertEqual(r.calls, ["git", CONFIG, "libs", "stale?", "stop", "build", "icons", "open"])
        self.assertIn("Done.", r.output)

    def test_the_config_is_written_without_inheriting_the_command_line(self):
        """setup_machine.main reads sys.argv when given None; install must hand it []."""
        r = Recorder()
        with mock.patch.object(sys, "argv", ["install.py", "C:/stray"]):
            r.run()
        self.assertIn(CONFIG, r.calls)

    def test_a_current_app_is_not_rebuilt(self):
        r = Recorder(stale=False)
        self.assertEqual(r.run(), 0)
        self.assertNotIn("build", r.calls)
        self.assertNotIn("stop", r.calls)
        self.assertIn("already built", r.output)


class TestItStopsAtTheFirstFailure(unittest.TestCase):
    def test_no_journal_means_no_libraries_and_no_build(self):
        r = Recorder(config=1)
        self.assertEqual(r.run(), 1)
        self.assertEqual(r.calls, ["git", CONFIG])
        self.assertNotIn("Done.", r.output)

    def test_failed_libraries_mean_no_build(self):
        r = Recorder(libs=False)
        self.assertEqual(r.run(), 1)
        self.assertNotIn("build", r.calls)
        self.assertNotIn("Done.", r.output)

    def test_an_app_that_will_not_close_is_not_built_over(self):
        r = Recorder(stops=False)
        self.assertEqual(r.run(), 1)
        self.assertNotIn("build", r.calls)

    def test_a_failed_build_is_a_failure(self):
        r = Recorder(builds=False)
        self.assertEqual(r.run(), 1)
        self.assertNotIn("icons", r.calls)
        self.assertNotIn("Done.", r.output)


class TestWhatIsNotFatal(unittest.TestCase):
    def test_missing_git_is_said_but_the_install_goes_on(self):
        r = Recorder(git=False)
        self.assertEqual(r.run(), 0)
        self.assertIn("Git was not found", r.output)
        self.assertIn("build", r.calls)

    def test_failed_icons_are_said_and_the_app_still_opens(self):
        r = Recorder(icons=1)
        self.assertEqual(r.run(), 0)
        self.assertIn("icons could not be made", r.output)
        self.assertEqual(r.calls[-1], "open")

    def test_an_app_that_cannot_be_opened_is_said(self):
        r = Recorder(opens=False)
        self.assertEqual(r.run(), 0)
        self.assertIn("double-click Baby Log.exe", r.output)


class TestWhereItRuns(unittest.TestCase):
    def test_anything_but_windows_is_refused_before_any_step(self):
        out = io.StringIO()
        with mock.patch.object(install.os, "name", "posix"), \
                mock.patch.object(install.setup_machine, "main") as cfg, \
                contextlib.redirect_stdout(out):
            self.assertEqual(install.main(), 1)
        cfg.assert_not_called()

    def test_an_old_python_is_refused_before_any_step(self):
        out = io.StringIO()
        with mock.patch.object(install.os, "name", "nt"), \
                mock.patch.object(install.sys, "version_info", (3, 9, 0)), \
                mock.patch.object(install.setup_machine, "main") as cfg, \
                contextlib.redirect_stdout(out):
            self.assertEqual(install.main(), 1)
        cfg.assert_not_called()
        self.assertIn("winget install", out.getvalue())

    def test_open_app_opens_only_an_app_that_exists(self):
        with mock.patch.object(install.update, "EXE", ROOT / "no such.exe"), \
                mock.patch.object(install.os, "startfile", create=True) as started:
            self.assertFalse(install.open_app())
        started.assert_not_called()


class TestTheBatchFile(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "install.bat").read_text(encoding="utf-8")

    def test_it_runs_the_installer_from_its_own_folder(self):
        self.assertIn('cd /d "%~dp0"', self.text)
        self.assertIn("python tools\\install.py", self.text)

    def test_it_checks_for_python_first_and_waits_so_messages_can_be_read(self):
        self.assertLess(self.text.index("python -c"), self.text.index("tools\\install.py"))
        self.assertGreaterEqual(self.text.count("pause"), 2)

    def test_it_forwards_no_arguments(self):
        self.assertNotIn("%*", self.text)

    def test_it_is_plain_ascii(self):
        """cmd reads a batch file in the console's code page; anything else turns to mojibake."""
        self.assertTrue(self.text.isascii())

    def test_no_parenthesis_inside_its_blocks_closes_one_early(self):
        """An unescaped ')' in an echo inside if ( ... ) ends the block there."""
        depth = 0
        for line in self.text.splitlines():
            s = line.strip()
            if s.upper().startswith("REM"):
                continue
            if s.endswith("("):
                depth += 1
                continue
            if s == ")":
                depth -= 1
                continue
            if depth:
                self.assertNotIn(")", s.replace("^)", ""), line)
        self.assertEqual(depth, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
