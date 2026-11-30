"""Copy the journal from one folder to another — the move from OneDrive to an iCloud Drive folder.

Only journal files travel: children/<C-…-rN-w>.json and events/<YYYY-MM-DD>/<E-…-rN-w>.json (the
one filename rule, store.NAME_RE). Nothing else in the source is touched or copied. Journal files
are immutable, so the copy is idempotent: a file already at the destination with the same bytes is
skipped, and one with different bytes is a conflict that stops the run without overwriting
anything. Run it again after the phones have switched to pick up what they wrote to the old
folder meanwhile.

    python tools/move_journal.py --from "<old folder>" --to "<new folder>" --dry-run
    python tools/move_journal.py --from "<old folder>" --to "<new folder>"
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from store import NAME_RE  # noqa: E402  — the one filename rule


def journal_files(root):
    """Relative paths of every journal file under root, children first, in a stable order."""
    root = Path(root)
    out = []
    kids = root / "children"
    if kids.is_dir():
        out += [f"children/{p.name}" for p in sorted(kids.iterdir()) if p.is_file() and NAME_RE.match(p.name)]
    events = root / "events"
    if events.is_dir():
        for day in sorted(events.iterdir()):
            if not day.is_dir() or day.name.startswith("."):
                continue
            out += [f"events/{day.name}/{p.name}" for p in sorted(day.iterdir())
                    if p.is_file() and NAME_RE.match(p.name)]
    return out


def plan(src, dst):
    """(to_copy, same, conflicts) as lists of relative paths."""
    to_copy, same, conflicts = [], [], []
    for rel in journal_files(src):
        a, b = Path(src) / rel, Path(dst) / rel
        if not b.exists():
            to_copy.append(rel)
        elif a.read_bytes() == b.read_bytes():
            same.append(rel)
        else:
            conflicts.append(rel)
    return to_copy, same, conflicts


def copy(src, dst, rels):
    """Copy each file, then read it back: a cloud folder that kept a short file must not pass."""
    for rel in rels:
        a, b = Path(src) / rel, Path(dst) / rel
        b.parent.mkdir(parents=True, exist_ok=True)
        tmp = b.with_name(b.name + ".part")
        shutil.copyfile(a, tmp)
        os.replace(tmp, b)
        if b.read_bytes() != a.read_bytes():
            raise OSError(f"{rel}: the copy does not match the original")


def verify(src, dst):
    """Every source journal file is at the destination with the same bytes."""
    missing = [rel for rel in journal_files(src) if not (Path(dst) / rel).exists()
               or (Path(dst) / rel).read_bytes() != (Path(src) / rel).read_bytes()]
    return missing


def main(argv=None):
    ap = argparse.ArgumentParser(description="Copy the Baby Log journal to a new folder")
    ap.add_argument("--from", dest="src", required=True)
    ap.add_argument("--to", dest="dst", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    src, dst = Path(a.src), Path(a.dst)
    if not (src / "events").is_dir() and not (src / "children").is_dir():
        print(f"No journal at {src}")
        return 2
    to_copy, same, conflicts = plan(src, dst)
    total = len(journal_files(src))
    print(f"source {src}: {total} journal files")
    print(f"to copy {len(to_copy)} · already there {len(same)} · conflicts {len(conflicts)}")
    if conflicts:
        for rel in conflicts[:20]:
            print("  conflict:", rel)
        print("Nothing copied: a file at the destination differs from the original.")
        return 1
    if a.dry_run:
        return 0
    copy(src, dst, to_copy)
    missing = verify(src, dst)
    print(f"copied {len(to_copy)} · destination now has {len(journal_files(dst))} journal files")
    if missing:
        print(f"NOT complete: {len(missing)} files missing or different, e.g. {missing[0]}")
        return 1
    print("Every journal file of the source is at the destination, byte for byte.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
