#!/usr/bin/env python3
"""Tests for the runner's window title and icon patch."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import build_runner  # noqa: E402

FRONTEND = '''SDL_Window* create_window(const char* title, int x, int y, int w, int h,
                          uint64_t flags) {
    return nullptr;
}
bool create_presentation() {
    presentation.windows[0] = create_window(
        presentation.separate ? "ndsrecomp - Top Screen"
                               : "ndsrecomp firmware preview",
        0, 0, 0, 0, 0);
    if (presentation.separate) {
        presentation.windows[1] = create_window(
            "ndsrecomp - Bottom Screen",
            0, 0, 0, 0, 0);
    } else {
        presentation.windows[1] = presentation.windows[0];
        presentation.renderers[1] = presentation.renderers[0];
    }
    const std::string top_title = !savestate_notice.empty()
        ? "ndsrecomp - " + savestate_notice
        : presentation.separate
        ? "ndsrecomp - Top Screen - " + fps_text + governor_text
        : "ndsrecomp firmware preview - " + fps_text + governor_text;
    const std::string bottom_title =
        "ndsrecomp - Bottom Screen - " + fps_text + governor_text;
}
'''


class WindowBrandingPatchTests(unittest.TestCase):
    def test_patch_is_idempotent_and_sets_title_and_icon(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            framework = Path(folder)
            src = framework / "runner" / "src"
            src.mkdir(parents=True)
            frontend = src / "frontend.cpp"
            frontend.write_text(FRONTEND, encoding="utf-8")

            build_runner.apply_window_branding_patch(framework)
            first = frontend.read_text(encoding="utf-8")
            build_runner.apply_window_branding_patch(framework)
            second = frontend.read_text(encoding="utf-8")

            self.assertEqual(first, second)
            self.assertIn('#include "window_icon.inc"', first)
            self.assertIn("kma_set_window_icon(presentation.windows[screen])", first)
            self.assertIn('"Kirby Mass Attack Recomp"', first)
            self.assertIn('"Kirby Mass Attack Recomp - Top Screen"', first)
            self.assertIn('"Kirby Mass Attack Recomp - Bottom Screen"', first)
            self.assertIn(
                '"Kirby Mass Attack Recomp - " + savestate_notice', first
            )
            self.assertNotIn("ndsrecomp firmware preview", first)
            self.assertTrue((src / "window_icon.inc").is_file())


if __name__ == "__main__":
    unittest.main()
