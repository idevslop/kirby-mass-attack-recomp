#!/usr/bin/env python3
"""Tests for the runner's Recomp Achievements source patch."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import build_runner  # noqa: E402


class AchievementPatchTests(unittest.TestCase):
    def test_patch_is_idempotent_and_adds_the_frame_hook(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            framework = root / "third_party" / "ndsrecomp"
            src = framework / "runner" / "src"
            src.mkdir(parents=True)
            (framework / "runner" / "CMakeLists.txt").write_text(
                "add_executable(nds_runner src/frontend.cpp)\n",
                encoding="utf-8",
            )
            frontend = src / "frontend.cpp"
            frontend.write_text(
                '#include "frontend.h"\n'
                "void frame() {\n"
                "        publish_input_debug();\n"
                "}\n",
                encoding="utf-8",
            )
            sdk = framework.parent / "RecompAchievements" / "sdk"
            sdk.mkdir(parents=True)
            (sdk / "CMakeLists.txt").write_text("project(rl_achievements C)\n")

            build_runner.apply_achievements_patch(framework)
            build_runner.apply_achievements_patch(framework)

            text = frontend.read_text(encoding="utf-8")
            self.assertIn('#include "recomp_achievements_bridge.h"', text)
            self.assertEqual(text.count("kma_achievements_frame();"), 1)
            cmake = (framework / "runner" / "CMakeLists.txt").read_text(
                encoding="utf-8"
            )
            self.assertEqual(
                cmake.count(build_runner.ACHIEVEMENTS_MARKER), 1
            )
            self.assertTrue((src / "recomp_achievements_bridge.cpp").is_file())
            self.assertTrue((src / "recomp_achievements_bridge.h").is_file())


if __name__ == "__main__":
    unittest.main()
