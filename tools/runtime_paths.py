#!/usr/bin/env python3
"""Locate bundled tools and data in source, PyInstaller and Nuitka builds.

Nuitka does not set ``sys.frozen``. In onefile mode it flattens modules beside
the unpacked payload, so ``Path(__file__).parent`` is the directory that holds
``patches/`` and other bundled data. PyInstaller extracts data to ``_MEIPASS``.
A source checkout keeps the repository root above ``tools/``.
"""

from __future__ import annotations

import sys
from pathlib import Path

_COMPILED = globals().get("__compiled__")
_PYINSTALLER = bool(getattr(sys, "frozen", False))


def data_root() -> Path:
    """Directory that contains ``third_party/`` and ``patches/``."""
    if _PYINSTALLER:
        return Path(sys._MEIPASS)
    if _COMPILED is not None:
        here = Path(__file__).resolve().parent
        # Nuitka usually flattens modules beside the payload, but keep the
        # source layout working if that changes.
        for candidate in (here, here.parent):
            if (candidate / "patches" / "ndsrecomp").is_dir():
                return candidate
            if (candidate / "third_party" / "ndsrecomp").is_dir():
                return candidate
        return here
    return Path(__file__).resolve().parents[1]
