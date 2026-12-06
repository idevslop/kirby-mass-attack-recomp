#!/usr/bin/env python3
"""Tests for the launcher window sizing on small displays."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import launcher_ui  # noqa: E402


class WindowFitTests(unittest.TestCase):
    def test_large_display_keeps_preferred_size(self) -> None:
        size, minimum = launcher_ui._fit_window(1920, 1080)
        self.assertEqual(size, (1440, 984))
        self.assertEqual(minimum, (1100, 820))

    def test_1366x768_shrinks_below_the_old_minimum(self) -> None:
        size, minimum = launcher_ui._fit_window(1366, 768)
        self.assertEqual(size, (1270, 672))
        self.assertLess(minimum[1], 820)
        self.assertLessEqual(size[1], 768)

    def test_small_display_never_exceeds_screen(self) -> None:
        for width, height in ((1024, 600), (1280, 720), (800, 480)):
            size, minimum = launcher_ui._fit_window(width, height)
            self.assertLessEqual(size[0], width)
            self.assertLessEqual(size[1], height)
            self.assertLessEqual(minimum[0], size[0])
            self.assertLessEqual(minimum[1], size[1])


if __name__ == "__main__":
    unittest.main()
