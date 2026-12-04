#!/usr/bin/env python3
"""Tests for `tools/nds_image.py`."""

from __future__ import annotations

import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TESTS))

from nds_fixture import build_fnt, build_fnt_with_folder, build_rom  # noqa: E402
from nds_image import NdsImage, classify_address  # noqa: E402


class NdsImageTests(unittest.TestCase):
    def test_reads_fat_and_names(self) -> None:
        fnt, ids = build_fnt(["a.bin", "b.bin"])
        files = [b"hello", b"world!"]
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "test.nds"
            build_rom(rom, arm9=b"\x00" * 0x40, arm7=b"\x00" * 0x20, files=files, fnt=fnt)

            image = NdsImage(rom)

            self.assertEqual(image.file_path(0), "a.bin")
            self.assertEqual(image.file_path(1), "b.bin")
            self.assertEqual(image.read_file(0), b"hello")
            self.assertEqual(image.file_size(1), 6)
            self.assertEqual(ids, {"a.bin": 0, "b.bin": 1})

    def test_reads_subfolder_names(self) -> None:
        fnt, _ids = build_fnt_with_folder(["root.bin"], "data", ["nested.bin"])
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "test.nds"
            build_rom(rom, files=[b"r", b"n"], fnt=fnt)

            image = NdsImage(rom)

            self.assertEqual(image.file_path(0), "root.bin")
            self.assertEqual(image.file_path(1), "data/nested.bin")

    def test_overlay_init_pointers(self) -> None:
        ram = 0x02100000
        pointers = [0x02100011, 0x02100021]
        blob = struct.pack("<II", *pointers) + b"\x00" * 0x20
        overlay = (0, ram, 0x100, 0x20, ram, ram + 8, 2, 0)
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "test.nds"
            build_rom(
                rom,
                files=[b"a", b"b", blob],
                fnt=build_fnt(["a.bin", "b.bin"])[0],
                overlays=[overlay],
            )

            image = NdsImage(rom)
            parsed = image.overlays[0]

            self.assertEqual(parsed.file_size, len(blob))
            self.assertEqual(image.overlay_init_pointers(parsed), pointers)
            self.assertIsNone(parsed.path)
            self.assertFalse(parsed.compressed)

    def test_classify_address(self) -> None:
        arm9 = (0x02000000, 0x1000)
        arm7 = (0x02380000, 0x1000)

        self.assertEqual(classify_address(0x02000010, arm9, arm7), "arm9+0x10")
        self.assertEqual(classify_address(0x02380020, arm9, arm7), "arm7+0x20")
        self.assertEqual(classify_address(0x02200000, arm9, arm7), "main-ram")
        self.assertEqual(classify_address(0x06000000, arm9, arm7), "vram")
        self.assertEqual(classify_address(0x02600000, arm9, arm7), "value")


if __name__ == "__main__":
    unittest.main()
