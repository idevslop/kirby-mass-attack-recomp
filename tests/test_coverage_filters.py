#!/usr/bin/env python3
"""Tests for captured-bank region/static dedup filters."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import build_ndsrecomp as b  # noqa: E402
import kirby_main_seeds  # noqa: E402
import kirby_overlay_seeds  # noqa: E402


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


class OverlaySeedBundleTests(unittest.TestCase):
    """Static overlays share one load base, so they need bundled seeds."""

    def test_overlay_26_has_cinematic_entry(self) -> None:
        seeds = kirby_overlay_seeds.seeds(26)
        self.assertGreater(len(seeds), 1000)
        addresses = {address & ~1 for address, _ in seeds}
        # Function entry that owns the 33-40 FPS loop at 0x022B6CD6.
        self.assertIn(0x022B6CCE, addresses)
        self.assertTrue(all(mode in ("arm", "thumb") for _, mode in seeds))

    def test_decoded_overlay_27_seeds(self) -> None:
        seeds = kirby_overlay_seeds.seeds(27)
        self.assertGreater(len(seeds), 2000)
        self.assertIn(0x022B6B2E, {address & ~1 for address, _ in seeds})

    def test_overlay_01_has_observed_seeds(self) -> None:
        seeds = kirby_overlay_seeds.seeds(1)
        self.assertGreater(len(seeds), 100)

    def test_main_stub_seeds(self) -> None:
        seeds = kirby_main_seeds.seeds()
        self.assertGreater(len(seeds), 100)
        addresses = {address & ~1 for address, _ in seeds}
        self.assertIn(0x020033A8, addresses)
        self.assertIn(0x02003F2C, addresses)

    def test_unknown_overlay_is_empty(self) -> None:
        self.assertEqual(kirby_overlay_seeds.seeds(9999), [])


if __name__ == "__main__":
    unittest.main()
