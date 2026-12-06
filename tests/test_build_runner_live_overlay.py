#!/usr/bin/env python3
"""Tests for the macOS live-overlay source guard."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))

import build_runner  # noqa: E402

SOURCE = (
    ROOT
    / "third_party"
    / "ndsrecomp"
    / "runner"
    / "src"
    / "live_overlay_platform.cpp"
)


@unittest.skipUnless(SOURCE.is_file(), "ndsrecomp submodule not checked out")
class LiveOverlayPatchTests(unittest.TestCase):
    def test_macos_guard_is_added_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "runner" / "src" / "live_overlay_platform.cpp"
            target.parent.mkdir(parents=True)
            shutil.copy2(SOURCE, target)

            build_runner.apply_live_overlay_patch(Path(folder))
            text = target.read_text(encoding="utf-8")

            self.assertIn("KMA macOS live-overlay guard", text)
            self.assertIn("#if defined(_WIN32) || defined(__linux__)", text)
            self.assertEqual(text.count("KMA macOS live-overlay guard"), 1)

            build_runner.apply_live_overlay_patch(Path(folder))
            self.assertEqual(
                text.count("KMA macOS live-overlay guard"),
                target.read_text(encoding="utf-8").count(
                    "KMA macOS live-overlay guard"
                ),
            )


if __name__ == "__main__":
    unittest.main()
