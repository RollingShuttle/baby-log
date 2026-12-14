"""
setup_machine.py — get the app running on another computer.

    python tools/setup_machine.py                       (install.bat runs it for you)
    python tools/setup_machine.py "D:/path/to/baby-log"  (the journal is elsewhere, or brand new)
    python tools/setup_machine.py --shared-workbook     (this computer writes the shared workbook)

config.yaml is the one file that cannot be shared between machines: it holds absolute paths, and
those paths contain a username. That is why it is gitignored, and why a fresh clone has everything
except the thing it needs to start. This writes one for the machine it is run on.

The journal is the family's shared iCloud Drive folder (since 30 Nov 2026), which iCloud for
Windows keeps under %USERPROFILE%\\iCloudDrive: `app data\\baby-log` there, else the shallowest
folder within three levels that looks like one (a shared folder someone else owns can sit at the
top). Looking like one means children\\ and events\\ with a child's file in children\\: while
iCloud is still bringing the folder down it can show the folders before the files, and a
computer set up from that half would see no child, offer to create a rival one, and decide the
workbook question below on nothing. It is never created here either — an empty folder made
before iCloud syncs would become a second journal the phones never see. A brand-new family names
its new, empty folder on the command line.

The workbook (Baby Log.xlsx and Day sheets\\) has one writer. A journal that already has a child
belongs to a family whose computer writes it, so this computer keeps its own copy in
Documents\\Baby Log: two computers rebuilding one file in iCloud — each within a minute of every
phone entry — leave conflicting copies. The answer comes from the child's file, not from whether
Baby Log.xlsx is visible yet, which during the first sync is a race. Only a brand-new journal, or
--shared-workbook (the first computer is retired or reinstalled), writes into the journal's
`Yisen File` folder.

Every config gets a fresh `device` ("pc-" and 4 hex): the name this computer signs its entries
with, so the PC and the laptop can tell each other's changes from their own (static/app.js
movedElsewhere). The first PC's config predates the key and the app reads that as "pc".

Nothing is overwritten: if config.yaml already exists it says so and stops.
"""
from __future__ import annotations

import os
import secrets
import subprocess
import sys
from pathlib import Path

TEMPLATE = "config.example.yaml"
TARGET = "config.yaml"
ICLOUD_DIR = "iCloudDrive"
JOURNAL_TAIL = Path("app data") / "baby-log"
SHARED_OUTPUT = "Yisen File"
LOCAL_OUTPUT = "Baby Log"
WORKBOOK = "Baby Log.xlsx"
CSIDL_PERSONAL = 5           # the Documents folder


def icloud_roots():
    """Where iCloud for Windows keeps iCloud Drive: %USERPROFILE%\\iCloudDrive, which is the home
    folder unless the profile was moved, so both are looked at, each once."""
    seen = []
    for base in (os.environ.get("USERPROFILE"), str(Path.home())):
        if base:
            p = Path(base) / ICLOUD_DIR
            if p.is_dir() and p not in seen:
                seen.append(p)
    return seen


def has_child(path):
    """children\\ holds a child's file and events\\ exists: a family's journal, synced far enough
    to set a computer up from. iCloud shows a not-yet-downloaded file under its real name, so
    this does not wait for the download, only for the listing."""
    children = path / "children"
    return (path / "events").is_dir() and children.is_dir() and \
        any(p.suffix == ".json" for p in children.iterdir())


def find_journal(roots, limit=3):
    """The shared journal, or None: its usual place, else the shallowest folder within `limit`
    levels that has a child — so a backup copy deeper down never wins over the live one."""
    for root in roots:
        usual = root / JOURNAL_TAIL
        if usual.is_dir() and has_child(usual):
            return usual
    for root in roots:
        for depth in range(1, limit + 1):
            hits = [p for p in root.glob("/".join(["*"] * depth)) if p.is_dir() and has_child(p)]
            if hits:
                return sorted(hits, key=lambda p: str(p).lower())[0]
    return None


def documents_folder():
    """The Documents folder Explorer shows. OneDrive's folder backup moves it into OneDrive on
    many laptops, so ~/Documents may be a folder nobody looks at; Windows itself knows."""
    if os.name == "nt":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_PERSONAL, None, 0, buf) == 0 \
                    and buf.value:
                return Path(buf.value)
        except Exception:                      # noqa: BLE001 — the plain guess below still works
            pass
    return Path.home() / "Documents"


def choose_output(journal, shared_workbook=False):
    """(folder, shared): the journal's Yisen File for a brand-new journal or when asked, else this
    computer's own Documents\\Baby Log (module docstring)."""
    shared = journal / SHARED_OUTPUT
    if shared_workbook:
        return shared, True
    if has_child(journal) or (shared / WORKBOOK).exists():
        return documents_folder() / LOCAL_OUTPUT, False
    return shared, True


def new_device():
    return f"pc-{secrets.token_hex(2)}"


def pin_folder(path):
    """Best effort, Windows only: mark the journal 'always keep on this device' so iCloud never
    leaves placeholders the reader would have to wait for or skip. Nothing here may fail the run —
    a journal that is not pinned still works, it just reads slower the first time.

    Two calls, because `attrib +P /S /D <folder>` does not go into the folder: /S takes the last
    part as a name to look for in the parent's tree, which pinned the journal's own entry and any
    other folder of that name under `app data`, and none of the files. `<folder>\\*` with /S /D
    pins everything inside, the way Explorer's *Always keep on this device* does."""
    if os.name != "nt":
        return False
    try:
        for args in (["attrib", "+P", str(path)],
                     ["attrib", "+P", "/S", "/D", str(Path(path) / "*")]):
            done = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=300)
            if done.returncode != 0:
                return False
        return True
    except Exception:                          # noqa: BLE001 — attrib missing, timeout, anything
        return False


def as_yaml_path(p):
    """Forward slashes read the same on every platform and avoid backslash escapes."""
    return str(p).replace("\\", "/")


def no_journal_help(roots):
    print("The shared baby-log folder is not on this computer yet, or not all of it.")
    if roots:
        print(f"Looked in: {', '.join(str(r) for r in roots)}")
    print()
    print("  1. Open iCloud for Windows, sign in with the Apple ID that has the baby-log folder,")
    print("     and turn on iCloud Drive.")
    print(f"  2. Wait until File Explorer shows iCloud Drive\\{JOURNAL_TAIL}")
    print("     with a file inside its children folder.")
    print("  3. Run this again. If the folder is somewhere else, or brand new and empty, give its path:")
    print('       python tools\\setup_machine.py "D:\\path\\to\\baby-log"')


USAGE = 'usage: python tools\\setup_machine.py ["path\\to\\baby-log"] [--shared-workbook]'


def main(argv=None, next_steps=True):
    argv = list(sys.argv[1:] if argv is None else argv)
    flags = [a for a in argv if a.startswith("--")]
    paths = [a for a in argv if not a.startswith("--")]
    if set(flags) - {"--shared-workbook"} or len(paths) > 1:
        print(USAGE)
        return 2
    shared_workbook = "--shared-workbook" in flags
    root = Path(__file__).resolve().parent.parent  # this script lives in tools/
    target = root / TARGET
    if target.exists():
        print(f"{TARGET} already exists here — leaving it alone.")
        print("Delete it first if you want this to build a new one.")
        return 0

    template = root / TEMPLATE
    if not template.exists():
        print(f"{TEMPLATE} is missing; this needs to be run inside the project folder.")
        return 1

    if paths:
        journal = Path(paths[0]).expanduser()
        if not journal.is_dir():
            print(f"There is no folder at {journal}.")
            return 1
    else:
        roots = icloud_roots()
        if not roots:
            print("No iCloud Drive folder found on this computer.")
            print()
            no_journal_help(roots)
            return 1
        print("iCloud Drive:")
        for r in roots:
            print(f"  {r}")
        journal = find_journal(roots)
        if journal is None:
            print()
            no_journal_help(roots)
            return 1

    output_folder, shared = choose_output(journal, shared_workbook)
    device = new_device()
    print()
    print("Found:")
    print(f"  journal       : {journal}")
    print(f"  output folder : {output_folder}")
    print(f"  this computer : {device} (the name its entries carry)")
    if shared:
        print("  This computer writes Baby Log.xlsx and the day sheets beside the journal.")
    else:
        print("  This family already has a computer writing Baby Log.xlsx beside the journal, so")
        print("  this one keeps its own copy here (two writers would leave conflicting copies).")
        print("  To make this one the writer instead (the other is retired): delete config.yaml,")
        print("  then run  python tools\\setup_machine.py --shared-workbook")
        # Only the local folder is made here. The shared one is left to the app, which creates
        # it on its first build: nothing is written into the journal before it is needed.
        output_folder.mkdir(parents=True, exist_ok=True)

    if not pin_folder(journal):
        print("  (could not pin the journal to this device; iCloud may leave placeholders)")

    text = template.read_text(encoding="utf-8")
    replacements = {
        "app_folder": as_yaml_path(journal),
        "output_folder": as_yaml_path(output_folder),
        "device": device,
    }
    out = []
    for line in text.splitlines():
        stripped = line.strip()
        key = stripped.split(":", 1)[0].strip() if ":" in stripped else ""
        if key in replacements and replacements[key] and not stripped.startswith("#"):
            indent = line[: len(line) - len(line.lstrip())]
            out.append(f'{indent}{key}: "{replacements[key]}"')
        else:
            out.append(line)
    target.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")

    print()
    print(f"Wrote {target}")
    if next_steps:
        print()
        print("Next: double-click install.bat — it installs the libraries, builds the app and")
        print("puts its icon on the Desktop.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
