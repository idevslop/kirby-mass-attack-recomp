#!/usr/bin/env python3
"""Tests for the generated runner window-icon include."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCLUDE = ROOT / "patches" / "ndsrecomp" / "window_icon.inc"


class WindowIconTests(unittest.TestCase):
    def test_include_defines_the_setter(self) -> None:
        text = INCLUDE.read_text(encoding="ascii")
        self.assertIn("static void kma_set_window_icon", text)
        self.assertIn("SDL_SetWindowIcon", text)


if __name__ == "__main__":
    unittest.main()
