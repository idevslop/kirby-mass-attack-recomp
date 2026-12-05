#!/usr/bin/env python3
"""Tests for the launcher's control-binding translation layer."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import launcher  # noqa: E402
import launcher_bindings as bindings  # noqa: E402


class BindingTests(unittest.TestCase):
    def test_empty_text_uses_defaults(self) -> None:
        self.assertEqual(
            bindings.parse_keyboard(""), bindings.DEFAULT_KEYBOARD
        )
        self.assertEqual(bindings.parse_pad(""), bindings.DEFAULT_PAD)

    def test_parse_accepts_spaces_and_round_trips(self) -> None:
        text = "26, 22, 4, 7, 13, 14, 24, 12, 20, 8, 40, 42"
        parsed = bindings.parse_keyboard(text)
        self.assertEqual(parsed[0], 26)
        self.assertEqual(bindings.format_bindings(parsed), text.replace(" ", ""))

    def test_rejects_wrong_count_and_ranges(self) -> None:
        with self.assertRaises(ValueError):
            bindings.parse_keyboard("1,2,3")
        with self.assertRaises(ValueError):
            bindings.parse_keyboard("512,2,3,4,5,6,7,8,9,10,11,12")
        with self.assertRaises(ValueError):
            bindings.parse_pad("27,2,3,4,5,6,7,8,9,10,11,12")
        with self.assertRaises(ValueError):
            bindings.parse_pad("1,2,3,4,5,6,7,8,9,10,11,12,13")

    def test_default_text_matches_presets(self) -> None:
        self.assertEqual(
            bindings.save_text(
                bindings.DEFAULT_KEYBOARD, bindings.DEFAULT_KEYBOARD
            ),
            "",
        )
        self.assertEqual(
            bindings.save_text(bindings.DEFAULT_PAD, bindings.DEFAULT_PAD),
            "",
        )
        custom = (1,) + bindings.DEFAULT_KEYBOARD[1:]
        text = bindings.save_text(custom, bindings.DEFAULT_KEYBOARD)
        self.assertNotEqual(text, "")
        self.assertNotIn(text, launcher.KEYBOARD_PRESETS.values())

    def test_assign_swaps_existing_binding(self) -> None:
        values = tuple(range(12))
        updated = bindings.assign_binding(values, 0, 2)
        self.assertEqual(updated[0], 2)
        self.assertEqual(updated[2], 0)
        self.assertEqual(updated[1], 1)

    def test_assign_zero_clears_without_swapping(self) -> None:
        values = tuple(range(12))
        updated = bindings.assign_binding(values, 5, 0)
        self.assertEqual(updated[5], 0)
        self.assertEqual(updated[6], 6)

    def test_keyboard_keysyms(self) -> None:
        self.assertEqual(bindings.key_to_scancode("a"), 4)
        self.assertEqual(bindings.key_to_scancode("Z"), 29)
        self.assertEqual(bindings.key_to_scancode("1"), 30)
        self.assertEqual(bindings.key_to_scancode("0"), 39)
        self.assertEqual(bindings.key_to_scancode("Up"), 82)
        self.assertEqual(bindings.key_to_scancode("F1"), 58)
        self.assertEqual(bindings.key_to_scancode("F13"), 104)
        self.assertEqual(bindings.key_to_scancode("KP_0"), 98)
        self.assertEqual(bindings.key_to_scancode("exclam"), 30)
        self.assertIsNone(bindings.key_to_scancode("XFAudioMedia"))

    def test_friendly_names(self) -> None:
        self.assertEqual(bindings.keyboard_name(82), "Up")
        self.assertEqual(bindings.keyboard_name(104), "F13")
        self.assertEqual(bindings.keyboard_name(0), "Unbound")
        self.assertEqual(bindings.pad_name(1), "A")
        self.assertEqual(bindings.pad_name(12), "D-Pad Up")
        self.assertEqual(bindings.pad_name(109), "Left Trigger")
        self.assertEqual(bindings.pad_name(111), "Right Trigger")

    def test_every_preset_parses(self) -> None:
        for text in launcher.KEYBOARD_PRESETS.values():
            bindings.parse_keyboard(text)
        for text in launcher.PAD_PRESETS.values():
            bindings.parse_pad(text)

    def test_remap_scope_is_l_r_and_start(self) -> None:
        self.assertEqual(
            tuple(bindings.BUTTONS[index] for index in bindings.REMAP_INDICES),
            ("L", "R", "Start"),
        )

    def test_remap_does_not_move_hidden_bindings(self) -> None:
        values = tuple(range(12))
        # Code 4 is A (hidden). L can use it without moving A.
        updated = bindings.assign_remap_binding(values, 8, 4)
        self.assertEqual(updated[8], 4)
        self.assertEqual(updated[4], 4)
        # R code 9 is visible; L/R still swap with each other.
        updated = bindings.assign_remap_binding(values, 8, 9)
        self.assertEqual(updated[8], 9)
        self.assertEqual(updated[9], 8)


if __name__ == "__main__":
    unittest.main()
