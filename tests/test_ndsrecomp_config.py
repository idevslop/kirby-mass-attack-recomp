#!/usr/bin/env python3
"""Tests for ndsrecomp config generation."""

from __future__ import annotations

import hashlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TESTS))

from nds_fixture import build_fnt, build_rom  # noqa: E402
from nds_image import NdsImage  # noqa: E402

import build_ndsrecomp  # noqa: E402


class ConfigTests(unittest.TestCase):
    def test_arm9_spec_and_config(self) -> None:
        arm9 = bytes(range(0x40))
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "test.nds"
            build_rom(rom, arm9=arm9, arm9_entry=0x02000004)
            image = NdsImage(rom)
            spec = build_ndsrecomp.arm9_spec(image, [(0x02000010, "thumb")])
            config = build_ndsrecomp.render_config(spec)

        self.assertEqual(spec.base, 0x02000000)
        self.assertEqual(spec.entry, 0x02000004)
        self.assertEqual(spec.bank, "kma_arm9_main")
        self.assertEqual(spec.entry_mode, "arm")
        self.assertIn(f'sha1 = "{hashlib.sha1(arm9).hexdigest()}"', config)
        self.assertIn("entry_pc = 0x02000004", config)
        self.assertIn('addr = 0x02000010', config)
        self.assertIn('mode = "thumb"', config)
        self.assertIn('id = "kma_arm9_main"', config)

    def test_overlay_spec_uses_init_pointer_mode(self) -> None:
        ram = 0x02100000
        blob = struct.pack("<I", ram + 0x11) + b"\x00" * 0x1C
        overlay = (3, ram, 0x100, 0x10, ram, ram + 4, 0, 0)
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "test.nds"
            build_rom(
                rom,
                files=[blob],
                fnt=build_fnt(["unused.bin"])[0],
                overlays=[overlay],
            )
            image = NdsImage(rom)
            spec = build_ndsrecomp.overlay_spec(image, image.overlays[0])
            config = build_ndsrecomp.render_config(spec)

        self.assertEqual(spec.bank, "kma_arm9_ov03")
        self.assertEqual(spec.entry, ram + 0x10)
        self.assertEqual(spec.entry_mode, "thumb")
        self.assertIn('addr = 0x02100010', config)
        self.assertIn('mode = "thumb"', config)

    def test_entry_seed_is_deduplicated(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "test.nds"
            build_rom(rom, arm9=bytes(0x10), arm9_entry=0x02000000)
            image = NdsImage(rom)
            spec = build_ndsrecomp.arm9_spec(
                image, [(0x02000000, "arm"), (0x02000000, "arm")]
            )
            config = build_ndsrecomp.render_config(spec)

        self.assertEqual(config.count("addr = 0x02000000"), 1)


if __name__ == "__main__":
    unittest.main()
