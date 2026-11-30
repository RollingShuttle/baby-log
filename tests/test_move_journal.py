"""tools/move_journal.py — copying the journal to a new folder (OneDrive to iCloud). Temp folders
only. Standalone or under discovery."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import move_journal as mj  # noqa: E402

CHILD = "children/C-20260921-123000-ab12-r1-0f0f.json"
EV1 = "events/2026-11-01/E-20261101-080000-cd34-r1-1a2b.json"
EV2 = "events/2026-11-02/E-20261102-090000-ef56-r2-3c4d.json"


class TestMove(unittest.TestCase):
    def setUp(self):
        self.src = Path(tempfile.mkdtemp())
        self.dst = Path(tempfile.mkdtemp()) / "new"
        for rel, body in ((CHILD, '{"child_id": 1}'), (EV1, '{"e": 1}'), (EV2, '{"e": 2}')):
            p = self.src / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body, encoding="utf-8")
        # Not journal files: never copied.
        (self.src / "meta").mkdir()
        (self.src / "meta" / "state.json").write_text("{}", encoding="utf-8")
        (self.src / "events" / "2026-11-01" / "notes.txt").write_text("x", encoding="utf-8")

    def run_tool(self, *extra):
        return mj.main(["--from", str(self.src), "--to", str(self.dst), *extra])

    def test_copies_only_journal_files_byte_for_byte(self):
        self.assertEqual(self.run_tool(), 0)
        self.assertEqual(sorted(mj.journal_files(self.dst)), sorted([CHILD, EV1, EV2]))
        self.assertFalse((self.dst / "meta").exists())
        self.assertFalse((self.dst / "events" / "2026-11-01" / "notes.txt").exists())
        self.assertEqual(mj.verify(self.src, self.dst), [])

    def test_dry_run_writes_nothing(self):
        self.assertEqual(self.run_tool("--dry-run"), 0)
        self.assertFalse(self.dst.exists())

    def test_a_second_run_copies_only_what_is_new(self):
        self.run_tool()
        late = "events/2026-11-03/E-20261103-100000-aa11-r1-5e6f.json"
        (self.src / late).parent.mkdir(parents=True)
        (self.src / late).write_text('{"e": 3}', encoding="utf-8")
        to_copy, same, conflicts = mj.plan(self.src, self.dst)
        self.assertEqual((to_copy, len(same), conflicts), ([late], 3, []))
        self.assertEqual(self.run_tool(), 0)
        self.assertTrue((self.dst / late).exists())

    def test_a_different_file_at_the_destination_stops_everything(self):
        self.run_tool()
        (self.dst / EV1).write_text('{"changed": true}', encoding="utf-8")
        late = "events/2026-11-03/E-20261103-100000-aa11-r1-5e6f.json"
        (self.src / late).parent.mkdir(parents=True)
        (self.src / late).write_text('{"e": 3}', encoding="utf-8")
        self.assertEqual(self.run_tool(), 1)
        self.assertFalse((self.dst / late).exists(), "nothing is copied when there is a conflict")
        self.assertEqual((self.dst / EV1).read_text(encoding="utf-8"), '{"changed": true}')


if __name__ == "__main__":
    unittest.main()
