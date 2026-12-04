#!/usr/bin/env python3
"""Tests for `tools/boot_trace.py` using small ARM/Thumb stubs."""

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

from nds_fixture import build_fnt, build_rom  # noqa: E402
from nds_image import NdsImage  # noqa: E402

import boot_trace  # noqa: E402


@unittest.skipUnless(boot_trace.HAVE_CAPSTONE, "capstone is not installed")
class BootTraceTests(unittest.TestCase):
    def test_follows_direct_call_and_records_svc(self) -> None:
        arm9 = bytearray(0x20)
        struct.pack_into("<I", arm9, 0x00, 0xEB000002)  # bl 0x02000010
        struct.pack_into("<I", arm9, 0x04, 0xE12FFF1E)  # bx lr
        struct.pack_into("<I", arm9, 0x10, 0xEF000012)  # svc 0x12
        struct.pack_into("<I", arm9, 0x14, 0xE12FFF1E)  # bx lr

        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "test.nds"
            build_rom(rom, arm9=bytes(arm9), arm9_entry=0x02000000)
            payload = boot_trace.analyze(NdsImage(rom), skip_overlays=True)

        trace = payload["arm9"]
        self.assertEqual(trace["stats"]["functions"], 2)
        self.assertEqual(trace["stats"]["svcs"], 1)
        self.assertEqual(trace["functions"][0]["calls"], [0x02000010])
        callee = trace["functions"][1]
        self.assertEqual(callee["address"], 0x02000010)
        self.assertEqual(callee["svcs"], [0x12])
        self.assertEqual(callee["termination"], "ret")

    def test_resolves_pc_literal_handoff_to_thumb(self) -> None:
        arm9 = bytearray(0x20)
        struct.pack_into("<I", arm9, 0x00, 0xE59F1000)  # ldr r1, [pc]
        struct.pack_into("<I", arm9, 0x04, 0xE12FFF11)  # bx r1
        struct.pack_into("<I", arm9, 0x08, 0x02000011)  # thumb entry | 1
        struct.pack_into("<H", arm9, 0x10, 0xDF12)      # svc 0x12
        struct.pack_into("<H", arm9, 0x12, 0x4770)      # bx lr

        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "test.nds"
            build_rom(rom, arm9=bytes(arm9), arm9_entry=0x02000000)
            payload = boot_trace.analyze(NdsImage(rom), skip_overlays=True)

        trace = payload["arm9"]
        self.assertEqual(trace["functions"][0]["termination"], "tail")
        self.assertEqual(len(trace["functions"]), 2)
        thumb = trace["functions"][1]
        self.assertEqual(thumb["address"], 0x02000010)
        self.assertEqual(thumb["mode"], "thumb")
        self.assertEqual(thumb["svcs"], [0x12])
        self.assertEqual(thumb["termination"], "ret")

    def test_traces_overlay_init_pointers(self) -> None:
        ram = 0x02100000
        thumb_code = struct.pack("<H", 0x4770)  # bx lr
        blob = struct.pack("<I", ram + 0x10 + 1) + b"\x00" * 0x0C + thumb_code
        overlay = (0, ram, 0x100, 0x10, ram, ram + 4, 0, 0)

        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "test.nds"
            build_rom(
                rom,
                arm9=bytes(0x10),
                files=[blob],
                fnt=build_fnt(["unused.bin"])[0],
                overlays=[overlay],
            )
            payload = boot_trace.analyze(NdsImage(rom), max_overlay_functions=8)

        self.assertEqual(len(payload["overlays"]), 1)
        parsed = payload["overlays"][0]
        self.assertEqual(parsed["seeds"], [ram + 0x10])
        self.assertEqual(len(parsed["functions"]), 1)
        self.assertEqual(parsed["functions"][0]["address"], ram + 0x10)
        self.assertEqual(parsed["functions"][0]["termination"], "ret")


if __name__ == "__main__":
    unittest.main()
