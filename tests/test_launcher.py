#!/usr/bin/env python3
"""Tests for the Kirby launcher and its RecompLauncher manifest."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import launcher  # noqa: E402


class LauncherTests(unittest.TestCase):
    def test_manifest_has_launch_and_prepare(self) -> None:
        data = json.loads(
            (ROOT / "recomplauncher.json").read_text(encoding="utf-8")
        )
        self.assertEqual(data["format"], 1)
        self.assertEqual(data["inputs"][0]["check"]["ids"], ["TADE"])
        self.assertIn("{input:game}", data["prepare"]["args"])
        self.assertIn("{data}/build", data["prepare"]["done"][0])
        self.assertIn("{data}/saves/kirby.sav", data["start"]["args"])
        self.assertTrue(data["settings"])

    def test_validate_rom_accepts_usa_game_code(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "game.nds"
            rom.write_bytes(b"\x00" * 0x200)
            data = bytearray(rom.read_bytes())
            data[0x0C:0x10] = b"TADE"
            rom.write_bytes(data)
            info = launcher.validate_rom(rom)

        self.assertEqual(info["game_code"], "TADE")

    def test_validate_rom_rejects_other_game(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "game.nds"
            rom.write_bytes(b"\x00" * 0x200)
            data = bytearray(rom.read_bytes())
            data[0x0C:0x10] = b"XXXX"
            rom.write_bytes(data)
            with self.assertRaises(SystemExit):
                launcher.validate_rom(rom)


if __name__ == "__main__":
    unittest.main()
