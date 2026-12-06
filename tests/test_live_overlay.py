#!/usr/bin/env python3
"""Tests for the live-overlay toolchain staging in the launcher."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import launcher  # noqa: E402


class OverlayToolchainStagingTests(unittest.TestCase):
    def test_copies_and_refreshes_by_version(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "release" / "overlay_toolchain"
            source.mkdir(parents=True)
            (source / "compile_live_shards.py").write_text(
                "# shard\n", encoding="utf-8"
            )
            (source / "VERSION.json").write_text('{"v": 1}\n', encoding="utf-8")
            (source / "tcc").mkdir()
            (source / "tcc" / "tcc.exe").write_bytes(b"tcc")

            work = root / "work"
            (work / "runner").mkdir(parents=True)
            with mock.patch.object(launcher, "IS_MACOS", False), mock.patch.object(
                launcher, "overlay_toolchain_source", return_value=source
            ):
                launcher.stage_overlay_toolchain(work)
                destination = work / "runner" / "overlay_toolchain"
                self.assertTrue((destination / "tcc" / "tcc.exe").is_file())
                self.assertEqual(
                    (destination / "VERSION.json").read_text(encoding="utf-8"),
                    '{"v": 1}\n',
                )

                # Same version: no second copy is needed, and a local edit
                # survives.
                (destination / "local.txt").write_text("keep", encoding="utf-8")
                launcher.stage_overlay_toolchain(work)
                self.assertTrue((destination / "local.txt").is_file())

                # A new toolchain version replaces the staged folder.
                (source / "VERSION.json").write_text(
                    '{"v": 2}\n', encoding="utf-8"
                )
                launcher.stage_overlay_toolchain(work)
                self.assertFalse((destination / "local.txt").exists())
                self.assertEqual(
                    (destination / "VERSION.json").read_text(encoding="utf-8"),
                    '{"v": 2}\n',
                )

    def test_missing_source_is_a_noop(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            with mock.patch.object(launcher, "IS_MACOS", False), mock.patch.object(
                launcher, "overlay_toolchain_source", return_value=None
            ):
                launcher.stage_overlay_toolchain(work)
            self.assertFalse((work / "runner" / "overlay_toolchain").exists())


if __name__ == "__main__":
    unittest.main()
