#!/usr/bin/env python3
"""Tests for the NDS metadata inspector."""

from __future__ import annotations

import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from inspect_nds import read_header  # noqa: E402


def build_rom(path: Path) -> None:
    header = bytearray(0x200)
    header[0x00:0x0C] = b"TESTGAME\0\0\0\0"
    header[0x0C:0x10] = b"TSTE"
    header[0x10:0x12] = b"01"
    struct.pack_into("<I", header, 0x20, 0x200)      # ARM9 offset
    struct.pack_into("<I", header, 0x24, 0x02000800)  # ARM9 entry
    struct.pack_into("<I", header, 0x28, 0x02000000)  # ARM9 RAM
    struct.pack_into("<I", header, 0x2C, 0x40)        # ARM9 size
    struct.pack_into("<I", header, 0x30, 0x240)       # ARM7 offset
    struct.pack_into("<I", header, 0x34, 0x02380000)  # ARM7 entry
    struct.pack_into("<I", header, 0x38, 0x02380000)  # ARM7 RAM
    struct.pack_into("<I", header, 0x3C, 0x20)        # ARM7 size
    struct.pack_into("<I", header, 0x80, 0x1000)      # ROM size
    struct.pack_into("<I", header, 0x84, 0x200)       # header size
    struct.pack_into("<I", header, 0x50, 0x400)       # overlay table offset
    struct.pack_into("<I", header, 0x54, 32)          # one overlay
    path.write_bytes(bytes(header) + bytes(0x1000 - 0x200))


class InspectNdsTests(unittest.TestCase):
    def test_reads_synthetic_header(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "test.nds"
            build_rom(rom)

            info = read_header(rom)

            self.assertEqual(info["title"], "TESTGAME")
            self.assertEqual(info["game_code"], "TSTE")
            self.assertEqual(info["arm9"]["size"], 0x40)
            self.assertEqual(info["arm7"]["entry"], 0x02380000)
            self.assertEqual(info["overlays"]["count"], 1)

    def test_rejects_tiny_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "tiny.nds"
            rom.write_bytes(b"\0" * 16)

            with self.assertRaises(ValueError):
                read_header(rom)


if __name__ == "__main__":
    unittest.main()
