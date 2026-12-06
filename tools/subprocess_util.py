#!/usr/bin/env python3
"""Keep helper processes from opening console windows on Windows.

The launcher is a console executable so ``--prepare`` can stream progress to
RecompLauncher. When the desktop window runs cmake, Ninja, the recompiler, or
the game runner, those children must not create their own terminals.
"""

from __future__ import annotations

import os
import subprocess


def no_window() -> dict[str, int]:
    """Return Popen keyword arguments that suppress a child console window."""
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}
