#!/usr/bin/env python3
"""Tests for the launcher's build ETA formatting."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import launcher_progress  # noqa: E402


class ProgressTests(unittest.TestCase):
    def test_eta_waits_for_a_usable_sample(self) -> None:
        self.assertEqual(launcher_progress.format_eta(0.0, 0.5), "ETA --:--")
        self.assertEqual(launcher_progress.format_eta(10.0, 0.04), "ETA --:--")

    def test_eta_counts_down_from_the_current_rate(self) -> None:
        self.assertEqual(launcher_progress.format_eta(60.0, 0.5), "ETA 01:00")
        self.assertEqual(launcher_progress.format_eta(30.0, 0.75), "ETA 00:10")

    def test_eta_finishes_and_clamps(self) -> None:
        self.assertEqual(launcher_progress.format_eta(60.0, 1.0), "ETA 00:00")
        self.assertEqual(launcher_progress.format_eta(1000.0, 0.1), "ETA 99:59")


if __name__ == "__main__":
    unittest.main()
