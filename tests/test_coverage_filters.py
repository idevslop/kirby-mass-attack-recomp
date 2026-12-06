#!/usr/bin/env python3
"""Tests for captured-bank region/static dedup filters."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import build_ndsrecomp as b  # noqa: E402


def spec(base: int, data: bytes) -> b.ImageSpec:
    return b.ImageSpec(
        key="test",
        name="test",
        bank="test",
        cpu="arm9",
        isa="armv5te",
        base=base,
        entry=base,
        data=data,
        seeds=[],
    )


class CaptureFilterTests(unittest.TestCase):
    def test_region_filter(self) -> None:
        self.assertTrue(b._capture_region_ok("arm9", 0x02004000, 0x52000))
        self.assertTrue(b._capture_region_ok("arm9", 0x00000000, 0x8000))
        self.assertFalse(b._capture_region_ok("arm9", 0x01FF8000, 0x5000))
        self.assertTrue(b._capture_region_ok("arm7", 0x03800000, 0x1000))
        self.assertFalse(b._capture_region_ok("arm7", 0x037FA000, 0x1000))

    def test_seed_static_dedup(self) -> None:
        data = bytes(range(64))
        fixed = spec(0x1000, data)
        same = data[:]
        self.assertTrue(
            b._capture_seeds_are_static(
                "arm9", 0x1000, same, [(0x1000, "thumb"), (0x1020, "thumb")], [fixed]
            )
        )
        changed = bytearray(same)
        changed[0x20] ^= 0xFF
        self.assertFalse(
            b._capture_seeds_are_static(
                "arm9", 0x1000, bytes(changed), [(0x1020, "thumb")], [fixed]
            )
        )
        self.assertFalse(
            b._capture_seeds_are_static(
                "arm9", 0x1000, same, [(0x2000, "thumb")], [fixed]
            )
        )


if __name__ == "__main__":
    unittest.main()
