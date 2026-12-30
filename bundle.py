"""
bundle.py — what Baby Log.exe carries a copy of, and whether that copy is older than the code
beside it.

The exe bundles the app modules, static/, docs/core.js and the string table, so a change to any of
them is invisible until the exe is rebuilt. A pull that brings commits triggers the rebuild, but on
the PC the code is written on nothing ever comes down: on 5 Dec 2026 the app still ran its 29 Nov
build four days after the growth disclaimer was committed here, and Update now said "Up to date".
app.py (the Settings card) and tools/update.py (rebuild or skip) both ask this module, so they
cannot disagree.
"""
from __future__ import annotations

import os
from pathlib import Path


def sources(root):
    """The files the exe is built from, under the checkout `root`."""
    root = Path(root)
    files = list(root.glob("*.py"))
    files += [p for p in (root / "static").rglob("*") if p.is_file()]
    files += [root / "docs" / "core.js", root / "i18n" / "strings.json"]
    return [p for p in files if p.is_file()]


def mark_built(exe, started):
    """Date the exe by when its build began, not when it was written. PyInstaller reads the code
    at the start and writes the exe a minute later, so a file saved in between is in the folder
    but not in the exe, and older than the exe: it would look current for good. Dated by the
    start, that file is newer and the next Update rebuilds. (Added on 30 Dec 2026 for what turned
    out to be fresh_env's bug; the gap is real, if narrow, so it stays.)"""
    os.utime(exe, (started, started))


def fresh_env(environ=None):
    """The environment without PyInstaller's notes to its onefile child (_PYI_ARCHIVE_FILE,
    _PYI_APPLICATION_HOME_DIR, ...). Anything the app starts inherits them, and a Baby Log.exe
    that finds _PYI_ARCHIVE_FILE naming its own path takes itself for that child: it skips
    unpacking and runs from the old copy's folder, which the updater's taskkill /F left behind.
    The Python inside is the new exe's, the static files the old ones: on 29 and 30 Dec 2026
    Update now rebuilt the app correctly and the window still showed yesterday's page."""
    env = os.environ if environ is None else environ
    return {k: v for k, v in env.items() if not k.upper().startswith("_PYI_")}


def is_stale(exe, root):
    """True when `exe` is missing or any file it is built from changed after its build began
    (mark_built; an exe built before that rule, after it was written)."""
    exe = Path(exe)
    if not exe.is_file():
        return True
    built = exe.stat().st_mtime
    return any(p.stat().st_mtime > built for p in sources(root))
