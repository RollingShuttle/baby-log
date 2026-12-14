"""
test_setup_machine.py — the second-machine setup.

    python tests/test_setup_machine.py

config.yaml is the one file that cannot be shared between computers, so this is the only thing
standing between a fresh clone and an app that will not start. The parts worth checking are the
ones that would go wrong quietly: pointing at the wrong folder, creating a rival journal before
iCloud has brought the real one down, a second computer rebuilding the shared workbook, or
overwriting a config that already works.

Nothing here may touch the real iCloud Drive or Documents: icloud_roots() reads the environment
and documents_folder() asks Windows, so every test that reaches main() patches both.
"""

# Run straight from the shell, only tests/ is on the path; discovered from the repo root, only
# the root is. Put all three where imports can find them so both ways of running behave alike.
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "tools")]

import os
import tempfile
import unittest
from unittest import mock

import setup_machine as sm
import yaml


def key_paths(tree, prefix=""):
    """Every dotted key in a nested mapping, so two configs can be compared shape for shape."""
    out = set()
    for k, v in (tree or {}).items():
        name = f"{prefix}{k}"
        out.add(name)
        if isinstance(v, dict):
            out |= key_paths(v, name + ".")
    return out


def make_journal(path, workbook=False, child=True):
    """A journal as iCloud brings it down: children/ with the child's file and events/, and the
    shared workbook when another computer already writes it. child=False is a brand-new journal,
    or one iCloud has listed the folders of but not yet the files."""
    (path / "children").mkdir(parents=True)
    (path / "events").mkdir()
    if child:
        (path / "children" / "C-20260926-195740-3b44-r1-0a0a.json").write_text("{}", encoding="utf-8")
    if workbook:
        (path / sm.SHARED_OUTPUT).mkdir()
        (path / sm.SHARED_OUTPUT / sm.WORKBOOK).write_bytes(b"PK")
    return path


class Sandbox:
    """A project folder, an iCloud Drive and a Documents folder, all under one temp dir."""

    def __init__(self, d, template=True):
        self.base = Path(d)
        self.work = self.base / "project"
        self.icloud = self.base / "iCloudDrive"
        self.docs = self.base / "Documents"
        self.work.mkdir()
        self.icloud.mkdir()
        if template:
            (self.work / sm.TEMPLATE).write_bytes((ROOT / sm.TEMPLATE).read_bytes())

    def run(self, argv=(), roots=None, pin=True):
        """main() with this sandbox's folders; returns its exit code."""
        was, sm.__file__ = sm.__file__, str(self.work / "tools" / "setup_machine.py")
        try:
            with mock.patch.object(sm, "icloud_roots",
                                   return_value=[self.icloud] if roots is None else roots), \
                    mock.patch.object(sm, "documents_folder", return_value=self.docs), \
                    mock.patch.object(sm, "pin_folder", return_value=pin) as pinned:
                code = sm.main(list(argv), next_steps=False)
            self.pinned = pinned
            return code
        finally:
            sm.__file__ = was

    def config(self):
        return yaml.safe_load((self.work / sm.TARGET).read_text(encoding="utf-8"))


class TestPathFormatting(unittest.TestCase):
    def test_windows_paths_are_written_with_forward_slashes(self):
        self.assertEqual(sm.as_yaml_path(Path(r"C:\Users\x\iCloudDrive\app data\baby-log")),
                         "C:/Users/x/iCloudDrive/app data/baby-log")

    def test_a_written_path_survives_a_yaml_round_trip(self):
        p = "C:/Users/x/iCloudDrive/app data/baby-log/Yisen File"
        self.assertEqual(yaml.safe_load(f'k: "{p}"')["k"], p)


class TestICloudDiscovery(unittest.TestCase):
    def test_both_the_profile_and_the_home_folder_are_looked_at_once_each(self):
        with tempfile.TemporaryDirectory() as d:
            profile, home = Path(d) / "profile", Path(d) / "home"
            (profile / sm.ICLOUD_DIR).mkdir(parents=True)
            (home / sm.ICLOUD_DIR).mkdir(parents=True)
            with mock.patch.dict(os.environ, {"USERPROFILE": str(profile)}), \
                    mock.patch.object(sm.Path, "home", return_value=home):
                self.assertEqual(sm.icloud_roots(), [profile / sm.ICLOUD_DIR, home / sm.ICLOUD_DIR])
            with mock.patch.dict(os.environ, {"USERPROFILE": str(home)}), \
                    mock.patch.object(sm.Path, "home", return_value=home):
                self.assertEqual(sm.icloud_roots(), [home / sm.ICLOUD_DIR])

    def test_no_icloud_folder_means_no_roots(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.dict(os.environ, {"USERPROFILE": d}), \
                    mock.patch.object(sm.Path, "home", return_value=Path(d)):
                self.assertEqual(sm.icloud_roots(), [])

    def test_the_usual_place_wins(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            make_journal(root / "baby-log")
            make_journal(root / sm.JOURNAL_TAIL)
            self.assertEqual(sm.find_journal([root]), root / sm.JOURNAL_TAIL)

    def test_a_half_synced_usual_place_is_not_taken(self):
        """iCloud can list children/ and events/ before their files; set up from that, the app
        would see no child and offer to create a rival one."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / sm.JOURNAL_TAIL).mkdir(parents=True)
            self.assertIsNone(sm.find_journal([root]), "an empty folder")
            for sub in ("children", "events"):
                (root / sm.JOURNAL_TAIL / sub).mkdir()
            self.assertIsNone(sm.find_journal([root]), "folders listed, no child file yet")
            (root / sm.JOURNAL_TAIL / "children" / "C-1-r1-aaaa.json").write_text("{}", encoding="utf-8")
            self.assertEqual(sm.find_journal([root]), root / sm.JOURNAL_TAIL)

    def test_a_shared_folder_at_the_top_is_found(self):
        """A participant sees the owner's shared folder at the top of their iCloud Drive."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            make_journal(root / "baby-log")
            (root / "Photos").mkdir()
            self.assertEqual(sm.find_journal([root]), root / "baby-log")

    def test_only_a_folder_that_looks_like_a_journal_counts(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "baby-log" / "children").mkdir(parents=True)     # no events/
            (root / "baby-log" / "children" / "C-1-r1-aaaa.json").write_text("{}", encoding="utf-8")
            (root / "notes" / "events").mkdir(parents=True)          # no children/
            make_journal(root / "empty", child=False)                # no child file
            self.assertIsNone(sm.find_journal([root]))

    def test_the_shallowest_journal_wins_over_a_copy_deeper_down(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            make_journal(root / "a" / "b" / "old-copy")
            make_journal(root / "z" / "baby-log")
            self.assertEqual(sm.find_journal([root]), root / "z" / "baby-log")

    def test_the_search_stops_three_levels_down(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            make_journal(root / "a" / "b" / "c" / "baby-log")
            self.assertIsNone(sm.find_journal([root]))
            make_journal(root / "a" / "b" / "baby-log")
            self.assertEqual(sm.find_journal([root]), root / "a" / "b" / "baby-log")


class TestTheWorkbookHasOneWriter(unittest.TestCase):
    def test_a_brand_new_journal_gets_it_beside_the_journal(self):
        with tempfile.TemporaryDirectory() as d:
            journal = make_journal(Path(d) / "baby-log", child=False)
            self.assertEqual(sm.choose_output(journal), (journal / sm.SHARED_OUTPUT, True))

    def test_a_family_journal_means_a_copy_in_documents_even_before_the_workbook_syncs(self):
        """The race the review found: Baby Log.xlsx not yet listed must not make this computer a
        second writer — the child's file decides."""
        with tempfile.TemporaryDirectory() as d:
            journal = make_journal(Path(d) / "baby-log")
            docs = Path(d) / "Documents"
            with mock.patch.object(sm, "documents_folder", return_value=docs):
                self.assertEqual(sm.choose_output(journal), (docs / sm.LOCAL_OUTPUT, False))

    def test_a_workbook_already_there_also_means_a_copy_in_documents(self):
        with tempfile.TemporaryDirectory() as d:
            journal = make_journal(Path(d) / "baby-log", workbook=True, child=False)
            docs = Path(d) / "Documents"
            with mock.patch.object(sm, "documents_folder", return_value=docs):
                self.assertEqual(sm.choose_output(journal), (docs / sm.LOCAL_OUTPUT, False))

    def test_asking_for_the_shared_workbook_gets_it(self):
        with tempfile.TemporaryDirectory() as d:
            journal = make_journal(Path(d) / "baby-log", workbook=True)
            self.assertEqual(sm.choose_output(journal, shared_workbook=True),
                             (journal / sm.SHARED_OUTPUT, True))

    def test_documents_is_a_folder_path(self):
        self.assertIsInstance(sm.documents_folder(), Path)

    @unittest.skipUnless(os.name == "nt", "the shell call is Windows only")
    def test_documents_is_the_folder_windows_reports_not_the_guess(self):
        """A laptop whose Documents OneDrive has moved: the shell's answer must win."""
        import ctypes
        asked = []

        def answer(hwnd, csidl, token, flags, buf):
            asked.append(csidl)
            buf.value = "C:\\Users\\x\\OneDrive\\Documents"
            return 0
        shell = mock.MagicMock()
        shell.shell32.SHGetFolderPathW.side_effect = answer
        with mock.patch.object(ctypes, "windll", shell, create=True):
            got = sm.documents_folder()
        self.assertEqual(got, Path("C:/Users/x/OneDrive/Documents"))
        self.assertEqual(asked, [5])

    def test_documents_falls_back_when_windows_will_not_say(self):
        """Patching os.name would break pathlib itself on Windows; failing the call does not."""
        import ctypes
        refusing = mock.MagicMock()
        refusing.shell32.SHGetFolderPathW.return_value = 0x80004005      # E_FAIL
        with mock.patch.object(ctypes, "windll", refusing, create=True):
            self.assertEqual(sm.documents_folder(), Path.home() / "Documents")


class TestItRefusesToClobber(unittest.TestCase):
    def test_an_existing_config_is_left_alone(self):
        """Someone running this twice on a working machine must not lose the paths that work,
        and must not have folders created either."""
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            make_journal(box.icloud / sm.JOURNAL_TAIL)
            existing = box.work / sm.TARGET
            existing.write_text("mine\n", encoding="utf-8")
            self.assertEqual(box.run(), 0)
            self.assertEqual(existing.read_text(encoding="utf-8"), "mine\n")
            self.assertFalse(box.docs.exists())
            self.assertFalse((box.icloud / sm.JOURNAL_TAIL / sm.SHARED_OUTPUT).exists())


def tree(path):
    return sorted(str(p.relative_to(path)) for p in path.rglob("*"))


class TestItWritesTheConfig(unittest.TestCase):
    def test_the_laptop_points_at_the_journal_and_keeps_its_workbook_locally(self):
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            journal = make_journal(box.icloud / sm.JOURNAL_TAIL, workbook=True)
            before = tree(journal)
            self.assertEqual(box.run(), 0)
            cfg = box.config()
            self.assertEqual(cfg["paths"]["app_folder"], sm.as_yaml_path(journal))
            self.assertEqual(cfg["paths"]["output_folder"],
                             sm.as_yaml_path(box.docs / sm.LOCAL_OUTPUT))
            self.assertTrue((box.docs / sm.LOCAL_OUTPUT).is_dir())
            self.assertEqual(tree(journal), before, "nothing written into the shared folder")
            box.pinned.assert_called_once_with(journal)

    def test_the_shared_workbook_when_asked_and_nothing_made_in_the_journal(self):
        """The app makes Yisen File on its first build; setup writes nothing into iCloud."""
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            journal = make_journal(box.icloud / sm.JOURNAL_TAIL)
            before = tree(journal)
            self.assertEqual(box.run(["--shared-workbook"]), 0)
            self.assertEqual(box.config()["paths"]["output_folder"],
                             sm.as_yaml_path(journal / sm.SHARED_OUTPUT))
            self.assertEqual(tree(journal), before)
            self.assertFalse(box.docs.exists())

    def test_a_brand_new_family_names_its_empty_folder(self):
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            new = box.icloud / sm.JOURNAL_TAIL
            new.mkdir(parents=True)
            self.assertEqual(box.run(), 1, "not found by itself while empty")
            self.assertEqual(box.run([str(new)]), 0)
            self.assertEqual(box.config()["paths"]["output_folder"],
                             sm.as_yaml_path(new / sm.SHARED_OUTPUT))

    def test_every_config_gets_its_own_device(self):
        names = set()
        for _ in range(3):
            with tempfile.TemporaryDirectory() as d:
                box = Sandbox(d)
                make_journal(box.icloud / sm.JOURNAL_TAIL)
                self.assertEqual(box.run(), 0)
                device = box.config()["device"]
                self.assertRegex(device, r"^pc-[0-9a-f]{4}$")
                names.add(device)
        self.assertGreater(len(names), 1)

    def test_an_unknown_flag_or_two_paths_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            make_journal(box.icloud / sm.JOURNAL_TAIL)
            self.assertEqual(box.run(["--writer"]), 2)
            self.assertEqual(box.run(["a", "b"]), 2)
            self.assertFalse((box.work / sm.TARGET).exists())

    def test_a_missing_journal_is_never_created(self):
        """An empty folder made before iCloud syncs would become a rival journal."""
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            self.assertEqual(box.run(), 1)
            self.assertEqual(list(box.icloud.iterdir()), [])
            self.assertFalse((box.work / sm.TARGET).exists())
            self.assertFalse(box.docs.exists())

    def test_no_icloud_stops_rather_than_guessing(self):
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            self.assertEqual(box.run(roots=[]), 1)
            self.assertFalse((box.work / sm.TARGET).exists())

    def test_a_journal_named_on_the_command_line_is_used(self):
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            elsewhere = make_journal(Path(d) / "D" / "baby-log")
            make_journal(box.icloud / sm.JOURNAL_TAIL)
            self.assertEqual(box.run([str(elsewhere)]), 0)
            self.assertEqual(box.config()["paths"]["app_folder"], sm.as_yaml_path(elsewhere))

    def test_a_named_folder_that_is_not_there_stops(self):
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            self.assertEqual(box.run([str(Path(d) / "nowhere")]), 1)
            self.assertFalse((box.work / sm.TARGET).exists())
            self.assertFalse((Path(d) / "nowhere").exists())

    def test_the_generated_config_has_the_templates_keys_exactly(self):
        """The template is the contract (SPEC §6.1): a key the rewrite dropped or invented would
        fail somewhere far from the cause."""
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            make_journal(box.icloud / sm.JOURNAL_TAIL)
            self.assertEqual(box.run(), 0)
            template = yaml.safe_load((ROOT / sm.TEMPLATE).read_text(encoding="utf-8"))
            written = box.config()
            self.assertEqual(key_paths(written), key_paths(template))
            self.assertEqual(key_paths(template), {
                "paths", "paths.app_folder", "paths.output_folder", "paths.local_data",
                "paths.backups", "paths.backup_keep", "device",
                "server", "server.host", "server.port", "server.bind_lan",
                "auth", "auth.client_id", "auth.authority", "auth.scopes",
                "auth.redirect_uri_dev", "auth.redirect_uri_prod",
            })
            # Only the two paths and the device change; the rest is the template's, verbatim.
            for section in ("server", "auth"):
                self.assertEqual(written[section], template[section])
            self.assertEqual(written["server"]["port"], 8766)
            self.assertNotIn(b"\r\n", (box.work / sm.TARGET).read_bytes())

    def test_a_failed_pin_never_fails_the_run(self):
        """Pinning is a nicety for placeholders; a machine without attrib still gets a config."""
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d)
            make_journal(box.icloud / sm.JOURNAL_TAIL)
            self.assertEqual(box.run(pin=False), 0)
            self.assertTrue((box.work / sm.TARGET).exists())

    def test_pinning_itself_swallows_every_failure(self):
        with mock.patch.object(sm.subprocess, "run", side_effect=OSError("no attrib")):
            self.assertFalse(sm.pin_folder(Path("Z:/nowhere")))

    @unittest.skipUnless(os.name == "nt", "attrib is Windows only")
    def test_pinning_reaches_every_file_and_nothing_beside_the_journal(self):
        """`attrib +P /S /D <folder>` pinned only folders named like it under the parent; the
        files inside, which are what iCloud must keep, stayed unpinned (review, 14 Dec 2026)."""
        PINNED = 0x80000
        with tempfile.TemporaryDirectory() as d:
            journal = make_journal(Path(d) / "app data" / "baby-log")
            (journal / "events" / "2026-12-01").mkdir()
            (journal / "events" / "2026-12-01" / "E-1-r1-aaaa.json").write_text("{}", encoding="utf-8")
            other = Path(d) / "app data" / "other" / "baby-log"
            other.mkdir(parents=True)
            self.assertTrue(sm.pin_folder(journal))
            for p in [journal, *journal.rglob("*")]:
                self.assertTrue(os.stat(p).st_file_attributes & PINNED, p)
            self.assertFalse(os.stat(other).st_file_attributes & PINNED)

    def test_a_missing_template_stops(self):
        with tempfile.TemporaryDirectory() as d:
            box = Sandbox(d, template=False)
            make_journal(box.icloud / sm.JOURNAL_TAIL)
            self.assertEqual(box.run(), 1)
            self.assertFalse((box.work / sm.TARGET).exists())


class TestTheTemplateItStartsFrom(unittest.TestCase):
    def test_the_template_carries_the_keys_it_rewrites(self):
        """If a key were renamed in the template this would write a config missing it, and the
        app would fail somewhere far away from the cause."""
        text = (ROOT / sm.TEMPLATE).read_text(encoding="utf-8")
        for key in ("app_folder", "output_folder"):
            self.assertIn(key + ":", text)

    def test_the_template_is_committed_and_the_config_is_not(self):
        """The template is the shareable half; config.yaml holds a username."""
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("config.yaml", ignored)
        self.assertTrue((ROOT / sm.TEMPLATE).exists())

    def test_the_template_points_at_the_icloud_layout(self):
        cfg = yaml.safe_load((ROOT / sm.TEMPLATE).read_text(encoding="utf-8"))
        self.assertTrue(cfg["paths"]["app_folder"].endswith("iCloudDrive/app data/baby-log"))
        self.assertEqual(cfg["paths"]["output_folder"],
                         cfg["paths"]["app_folder"] + "/" + sm.SHARED_OUTPUT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
