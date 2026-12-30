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
    at the start and writes the exe minutes later, so a file saved in between is in the folder
    but not in the exe — and older than the exe, so it looked current. On 29 Dec 2026 an exe
    written at 12:20:58 carried the app.js from before the 12:17 save, and Update now said "Up to
    date" over it. Dated by the start, that file is newer and the next Update rebuilds."""
    os.utime(exe, (started, started))


def is_stale(exe, root):
    """True when `exe` is missing or any file it is built from changed after its build began
    (mark_built; an exe built before that rule, after it was written)."""
    exe = Path(exe)
    if not exe.is_file():
        return True
    built = exe.stat().st_mtime
    return any(p.stat().st_mtime > built for p in sources(root))
