"""
install.py — set Baby Log up on this computer, once: a laptop beside the PC, or a new PC.

    double-click install.bat    (or: python tools/install.py)

Python, Git and iCloud for Windows are installed by hand first (guide/RUNNING.md, Part 5). Then
this does in order what used to be five commands, and stops at the first that fails, saying what
to do about it: config.yaml (setup_machine.py finds the shared iCloud folder), the libraries, the
app itself (Baby Log.exe, built here because it bundles this checkout), the Desktop and Start-menu
icons, and finally it opens the app.

Running it again is safe: an existing config.yaml is kept, the build is skipped while the app is
current, the icons are replaced. It writes nothing into the journal and never runs paper.py —
the child and the paper entries are already in the shared folder.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))    # the other tools sit beside this one

import make_shortcut  # noqa: E402
import setup_machine  # noqa: E402
import update  # noqa: E402

# Path.write_text(newline=) in setup_machine needs 3.10; Flask 3.1 itself needs 3.9.
MIN_PYTHON = (3, 10)
STEPS = 5


def step(n, text):
    print()
    print(f"[{n}/{STEPS}] {text}")


def open_app():
    if os.name == "nt" and update.EXE.exists():
        os.startfile(str(update.EXE))
        return True
    return False


def main():
    print("Baby Log — install on this computer")
    print("=" * 46)
    if os.name != "nt":
        print("This installs the Windows app. Anywhere else: pip install -r requirements.txt,")
        print("then python launch.py.")
        return 1
    if sys.version_info < MIN_PYTHON:
        print(f"This Python is {sys.version.split()[0]}; Baby Log needs "
              f"{MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer.")
        print("In PowerShell:  winget install -e --id Python.Python.3.12   then run this again.")
        return 1
    git, _ = update.run(["git", "--version"])
    if not git:
        # Not fatal: the app runs without it. Only Settings → Update now needs it.
        print("Git was not found. The app will work, but Update now cannot fetch new versions")
        print("until it is installed:  winget install -e --id Git.Git")

    # The settings first: a missing iCloud folder is the likely stop, and it should come before
    # the minute of downloading libraries, not after.
    step(1, "This computer's settings (config.yaml)")
    code = setup_machine.main([], next_steps=False)
    if code:
        return code

    step(2, "The libraries")
    if not update.install_requirements():
        return 1
    print("  installed.")

    step(3, "The app (Baby Log.exe)")
    if update.exe_is_stale():
        if not update.stop_app() or not update.rebuild():
            return 1
    else:
        print("  already built from this code.")

    step(4, "The Desktop and Start-menu icons")
    if make_shortcut.main():
        # Said out loud, as update.py does: the app is built and fine without them.
        print("  the icons could not be made — the app itself is fine: run")
        print("  python tools\\make_shortcut.py  later, or open Baby Log.exe in this folder.")

    step(5, "Opening Baby Log")
    if not open_app():
        print("  could not open it; double-click Baby Log.exe in this folder.")
    print()
    print("Done. In the app: Settings → Label (who logs from here) → the name of whoever uses")
    print("this computer → Save settings. Entries appear on the phones and the PC through iCloud.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
