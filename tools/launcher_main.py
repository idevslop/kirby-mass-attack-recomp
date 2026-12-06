#!/usr/bin/env python3
"""PyInstaller entry point for the launcher.

Running ``launcher.py`` directly would create a second module instance when
``launcher_ui`` and ``launcher_update_ui`` import it. That split global state
(notably the launcher log stream) between ``__main__`` and ``launcher``.
Importing the module first keeps one instance for the whole process.
"""

from __future__ import annotations

import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import launcher  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(launcher.main())
