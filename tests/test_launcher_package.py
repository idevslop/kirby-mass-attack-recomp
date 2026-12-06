#!/usr/bin/env python3
"""Tests for launcher packaging paths and version metadata."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import build_launcher_exe  # noqa: E402
import launcher  # noqa: E402
import runtime_paths  # noqa: E402


class LauncherPackagingTests(unittest.TestCase):
    def test_numeric_version_pads_to_four_parts(self) -> None:
        self.assertEqual(
            build_launcher_exe.numeric_version("v0.0.18"), "0.0.18.0"
        )
        self.assertEqual(
            build_launcher_exe.numeric_version("0.0.18-rc2"), "0.0.18.0"
        )
        self.assertEqual(build_launcher_exe.numeric_version("1.2"), "1.2.0.0")
        self.assertEqual(build_launcher_exe.numeric_version("v2"), "2.0.0.0")

    def test_source_data_root_is_the_repository(self) -> None:
        self.assertEqual(
            runtime_paths.data_root().resolve(), TOOLS.parent.resolve()
        )

    def test_nuitka_root_uses_the_onefile_directory(self) -> None:
        from types import SimpleNamespace
        from unittest import mock

        with tempfile.TemporaryDirectory() as folder:
            compiled = SimpleNamespace(containing_dir=folder)
            with mock.patch.object(launcher, "_COMPILED", compiled), mock.patch.object(
                launcher, "_PYINSTALLER", False
            ):
                self.assertEqual(
                    launcher._frozen_root(), Path(folder).resolve()
                )


if __name__ == "__main__":
    unittest.main()
