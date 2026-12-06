#!/usr/bin/env python3
"""Tests for staging the release framework into the writable work tree."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import build_runner  # noqa: E402


class StageSourceTests(unittest.TestCase):
    def test_stage_source_copies_into_work(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "release" / "ndsrecomp"
            (source / "runner" / "src").mkdir(parents=True)
            (source / "runner" / "src" / "debug_server.cpp").write_text(
                "original", encoding="utf-8"
            )
            destination = Path(folder) / "work" / "framework" / "ndsrecomp"

            result = build_runner.stage_source(source, destination)

            self.assertEqual(result, destination)
            self.assertEqual(
                (destination / "runner" / "src" / "debug_server.cpp").read_text(
                    encoding="utf-8"
                ),
                "original",
            )

    def test_stage_source_normalizes_future_timestamps(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "release"
            source.mkdir()
            future_file = source / "future.txt"
            future_file.write_text("x", encoding="utf-8")
            future = time.time() + 86400
            os.utime(future_file, (future, future))
            destination = Path(folder) / "work" / "staged"

            build_runner.stage_source(source, destination)

            self.assertLessEqual(
                (destination / "future.txt").stat().st_mtime,
                time.time() + 1,
            )

    def test_stage_source_replaces_a_stale_copy(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "release"
            source.mkdir()
            (source / "file.txt").write_text("new", encoding="utf-8")
            destination = Path(folder) / "work" / "staged"
            destination.mkdir(parents=True)
            (destination / "file.txt").write_text("old", encoding="utf-8")

            build_runner.stage_source(source, destination)

            self.assertEqual(
                (destination / "file.txt").read_text(encoding="utf-8"), "new"
            )


if __name__ == "__main__":
    unittest.main()
