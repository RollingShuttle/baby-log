"""
update.py — bring this machine up to date.

    python tools/update.py    (or double-click update.bat)

Fetches the latest code, reinstalls the libraries if they changed, and rebuilds the app. Meant to
be the only thing you run: doing it by hand means remembering to quit the app first, and forgetting
that is silent — the rebuild fails or is skipped and you carry on using yesterday's copy with
nothing on screen to say so.

Four things it is careful about:

  * The running app holds its own .exe open, so the build cannot replace it. That is stopped first,
    and only after the pull has actually brought something new.
  * config.yaml, data/ and Baby Log.xlsx are yours and are not in the repository, so a pull cannot
    touch them. If you have edited any tracked file yourself, the pull is refused rather than
    forced, and it says which file.
  * The libraries are only reinstalled when requirements.txt actually changed.
  * The rebuild is skipped when nothing came down and the app is newer than every file it is
    built from, because it takes twenty seconds and would otherwise run every time for nothing.
    "Nothing came down" alone is not enough: on the PC the code is written on, nothing ever does
    (bundle.is_stale).
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # this script lives in tools/
EXE = ROOT / "Baby Log.exe"
REQUIREMENTS = ROOT / "requirements.txt"

sys.path.insert(0, str(ROOT))   # bundle.py sits at the root, beside the app it describes
import bundle  # noqa: E402


def run(args, **kw):
    """Run a command in the project folder and hand back (ok, output)."""
    try:
        done = subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", **kw)
    except FileNotFoundError:
        return False, f"{args[0]} is not installed, or not on the PATH."
    return done.returncode == 0, (done.stdout or "") + (done.stderr or "")


def exe_is_stale():
    """The app is missing or older than the code it is built from."""
    return bundle.is_stale(EXE, ROOT)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""


def app_is_running():
    if os.name != "nt":
        return False
    ok, out = run(["tasklist", "/FI", "IMAGENAME eq Baby Log.exe"])
    return ok and "Baby Log.exe" in out


def stop_app():
    """The app holds its own executable open, so it has to go before the build can replace it.

    Nothing is lost by this. Every saved entry is already a file in the journal, and a running
    timer is a saved revision, so stopping it loses nothing.
    """
    if not app_is_running():
        return True
    print("Closing the running app so it can be replaced...")
    run(["taskkill", "/F", "/IM", "Baby Log.exe"])
    for _ in range(20):
        if not app_is_running():
            return True
        time.sleep(0.25)
    print("  it is still running. Quit it from the notification area and run this again.")
    return False


def check_repo():
    ok, out = run(["git", "rev-parse", "--is-inside-work-tree"])
    if not ok:
        print("This folder is not a git checkout, so there is nothing to update from.")
        print("Re-clone it with:")
        print("  git clone https://github.com/RollingShuttle/baby-log.git")
        return False
    ok, out = run(["git", "status", "--porcelain", "--untracked-files=no"])
    if ok and out.strip():
        print("You have your own changes to files that are tracked here:")
        for line in out.strip().splitlines()[:10]:
            print("  " + line.strip())
        print()
        print("The update was stopped rather than overwrite them. Undo them, or move them aside,")
        print("then run this again. (config.yaml and data/ are not tracked and are never touched.)")
        return False
    return True


def pull():
    """Returns (ok, brought_something_new)."""
    print("Fetching the latest version...")
    ok, head = run(["git", "rev-parse", "HEAD"])
    was = head.strip() if ok else ""
    ok, out = run(["git", "pull", "--ff-only"])
    if not ok:
        print("  could not fetch:")
        print("  " + out.strip().replace("\n", "\n  "))
        print()
        print("If that mentions the network, try again when you are online.")
        return False, False
    ok2, now = run(["git", "rev-parse", "HEAD"])
    changed = ok2 and now.strip() != was
    if changed:
        _, log = run(["git", "log", "--oneline", f"{was}..HEAD"])
        lines = [l for l in log.strip().splitlines() if l.strip()]
        print(f"  {len(lines)} new change{'' if len(lines) == 1 else 's'}:")
        for line in lines[:12]:
            print("    " + line)
        if len(lines) > 12:
            print(f"    ... and {len(lines) - 12} more")
    else:
        print("  already up to date.")
    return True, changed


def install_requirements():
    print("Installing the libraries it needs...")
    ok, out = run([sys.executable, "-m", "pip", "install", "--quiet",
                   "--disable-pip-version-check", "-r", str(REQUIREMENTS)])
    if not ok:
        print("  that failed:")
        print("  " + out.strip().replace("\n", "\n  ")[:800])
    return ok


def rebuild():
    """The app bundles its own copy of the code, so a pull alone changes nothing about it."""
    print("Rebuilding the app (about twenty seconds)...")
    ok, out = run([sys.executable, "-m", "pip", "install", "--quiet",
                   "--disable-pip-version-check", "pyinstaller"])
    if not ok:
        print("  could not install the build tool:")
        print("  " + out.strip()[:600])
        return False
    started = time.time()          # before PyInstaller reads a file: see bundle.mark_built
    ok, out = run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onefile",
        "--name", "Baby Log",
        "--icon", str(ROOT / "icon.ico"),
        "--add-data", f"{ROOT / 'static'};static",
        "--add-data", f"{ROOT / 'docs' / 'core.js'};docs",
        "--add-data", f"{ROOT / 'i18n' / 'strings.json'};i18n",
        "--hidden-import", "pystray._win32",
        "--distpath", str(ROOT),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
        str(ROOT / "launch.py"),
    ])
    if not ok:
        print("  the build failed:")
        print("  " + out.strip()[-900:].replace("\n", "\n  "))
        return False
    if EXE.exists():
        bundle.mark_built(EXE, started)
    print(f"  built {EXE.name}")
    return True


def start_app():
    """Open the freshly built app again: the in-app Update button closed it to rebuild."""
    if os.name == "nt" and EXE.exists():
        print("Opening it again...")
        os.startfile(str(EXE))


def forget_frozen_parent():
    """Started by the app's Update now, this process inherits the app's PyInstaller variables;
    the exe it reopens would take them for its own and run from the old copy's folder
    (bundle.fresh_env). They go before anything is started. An app built before 30 Dec 2026
    passes them on, so this side has to drop them too."""
    for key in set(os.environ) - set(bundle.fresh_env()):
        del os.environ[key]


def main(relaunch=False):
    forget_frozen_parent()
    print("Baby Log — update")
    print("=" * 46)

    if not check_repo():
        return 1

    before = digest(REQUIREMENTS)
    ok, changed = pull()
    if not ok:
        return 1

    if not changed and not exe_is_stale():
        print()
        print("Nothing to do — this machine is already current.")
        return 0
    if not changed and EXE.exists():
        print("  the app is older than the code on this PC, so it is rebuilt.")

    if digest(REQUIREMENTS) != before:
        print("requirements.txt changed.")
        if not install_requirements():
            return 1

    if not stop_app():
        return 1
    if not rebuild():
        return 1

    # Said out loud rather than swallowed: the shortcut is how the app gets opened, and a
    # silent failure here would leave "Done." standing over an icon pointing at nothing.
    ok, out = run([sys.executable, str(ROOT / "tools" / "make_shortcut.py")])
    if not ok:
        print("  the Desktop icon could not be refreshed:")
        print("  " + out.strip()[-300:].replace("\n", "\n  "))
        print("  the app itself is built and fine — run tools/make_shortcut.py by hand.")
    print()
    print("Done. Open it from the Desktop icon.")
    if relaunch:
        start_app()
    return 0


if __name__ == "__main__":
    # --relaunch: started by the app's Update button. Its window closes by itself on success
    # and waits on failure, so the message can be read.
    RELAUNCH = "--relaunch" in sys.argv[1:]
    code = main(relaunch=RELAUNCH)
    if RELAUNCH:
        if code:
            input("\nPress Enter to close this window.")
        else:
            time.sleep(3)
    sys.exit(code)
