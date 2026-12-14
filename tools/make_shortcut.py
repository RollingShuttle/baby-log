"""
make_shortcut.py — put "Baby Log" on the Desktop and in the Start menu.

    python tools/make_shortcut.py

Creates ordinary Windows shortcuts with the app icon, pointing at the packaged
"Baby Log.exe" when it has been built and at run.bat otherwise. Delete them like any
other shortcut; nothing else is installed or registered.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # this script lives in tools/
EXE = ROOT / "Baby Log.exe"
BAT = ROOT / "run.bat"
ICON = ROOT / "icon.ico"
NAME = "Baby Log.lnk"


def target():
    """Prefer the packaged app: it has no console at all. Fall back to run.bat, which does the
    same job through Python and leaves a minimised console behind."""
    return EXE if EXE.exists() else BAT


CSIDL_DESKTOPDIRECTORY = 0x10


def desktop_folder():
    """The Desktop Explorer shows. OneDrive's folder backup moves it into OneDrive on many
    laptops, and an icon in %USERPROFILE%\\Desktop then lands where nobody sees it."""
    if os.name == "nt":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_DESKTOPDIRECTORY, None, 0,
                                                      buf) == 0 and buf.value:
                return Path(buf.value)
        except Exception:                      # noqa: BLE001 — the plain guess below still works
            pass
    return Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop"


def destinations():
    yield desktop_folder() / NAME
    appdata = os.environ.get("APPDATA")
    if appdata:
        yield Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / NAME


def make(dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    script = (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut('%s');"
        "$s.TargetPath = '%s';"
        "$s.WorkingDirectory = '%s';"
        "$s.IconLocation = '%s';"
        "$s.WindowStyle = 1;"
        "$s.Description = 'Baby Log';"
        "$s.Save()"
    ) % (dest, target(), ROOT, ICON)
    done = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                          capture_output=True, text=True)
    if done.returncode != 0:
        print("  could not create %s: %s" % (dest, done.stderr.strip()))
        return False
    print("  created %s" % dest)
    return True


def main():
    if os.name != "nt":
        print("Windows only - on anything else just run: python launch.py")
        return 1
    if not target().exists():
        print("Neither the app nor run.bat is in %s" % ROOT)
        return 1
    print("Pointing shortcuts at %s" % target().name)
    made = [make(d) for d in destinations()]
    if any(made):
        print()
        print("Done. Open it from the Desktop or the Start menu.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
