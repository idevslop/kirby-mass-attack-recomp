#!/usr/bin/env python3
"""Tests for suppressing child console windows."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import subprocess_util  # noqa: E402


class NoWindowTests(unittest.TestCase):
    def test_no_window_matches_platform(self) -> None:
        flags = subprocess_util.no_window()
        if os.name == "nt":
            self.assertEqual(
                flags, {"creationflags": subprocess.CREATE_NO_WINDOW}
            )
        else:
            self.assertEqual(flags, {})


if __name__ == "__main__":
    unittest.main()
