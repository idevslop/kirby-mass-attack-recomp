#!/usr/bin/env python3
"""Tests for the runner build helper."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import build_runner  # noqa: E402


class RunnerPatchTests(unittest.TestCase):
    def test_patch_works_without_git(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            framework = Path(folder)
            source = framework / "runner" / "src" / "debug_server.cpp"
            source.parent.mkdir(parents=True)
            source.write_text(
                "\n".join(
                    [
                        '#include "state.h"',
                        "#if defined(NDS_ARM9_DYNARMIC)",
                        '#include "arm9_native.h"',
                        "#endif",
                        '#include "execution_model.h"',
                    ]
                ),
                encoding="utf-8",
            )

            build_runner.apply_runner_patch(framework)
            first = source.read_text(encoding="utf-8")
            build_runner.apply_runner_patch(framework)
            second = source.read_text(encoding="utf-8")

        self.assertNotIn("#if defined(NDS_ARM9_DYNARMIC)", first)
        self.assertIn('#include "arm9_native.h"', first)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
