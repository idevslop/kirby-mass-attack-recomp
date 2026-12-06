#!/usr/bin/env python3
"""Tests for coverage-guided bank seeding."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import build_ndsrecomp  # noqa: E402
import kirby_runtime_seeds  # noqa: E402


def make_spec(key: str, bank: str, cpu: str, base: int, data: bytes):
    return build_ndsrecomp.ImageSpec(
        key=key,
        name=key,
        bank=bank,
        cpu=cpu,
        isa="armv5te",
        base=base,
        entry=base,
        data=data,
        seeds=[],
    )


class FakeImage:
    raw = b"rom"
    arm7_data = bytes(0x24000)
    title = "Test"


class BundledRuntimeAliasTests(unittest.TestCase):
    def test_verified_rom_gets_both_arm7_runtime_bases(self) -> None:
        with mock.patch.object(
            build_ndsrecomp,
            "sha1",
            return_value=kirby_runtime_seeds.ROM_SHA1,
        ):
            specs = build_ndsrecomp.bundled_runtime_alias_specs(
                FakeImage(), set()
            )
        by_base = {spec.base: spec for spec in specs}
        self.assertEqual(set(by_base), {0x027D2914, 0x037F7D1C})
        self.assertEqual(by_base[0x027D2914].seeds[0][0], 0x027E0350)
        self.assertEqual(by_base[0x037F7D1C].seeds[0][0], 0x037F8424)
        self.assertGreater(len(by_base[0x037F7D1C].seeds), 1000)
        for spec in specs:
            self.assertEqual(spec.cpu, "arm7")
            self.assertEqual(spec.isa, "armv4t")
            self.assertTrue(spec.bank.startswith("kma_arm7_runtime_"))

    def test_other_rom_is_ignored(self) -> None:
        with mock.patch.object(build_ndsrecomp, "sha1", return_value="other"):
            specs = build_ndsrecomp.bundled_runtime_alias_specs(
                FakeImage(), set()
            )
        self.assertEqual(specs, [])

    def test_coverage_alias_base_is_not_duplicated(self) -> None:
        with mock.patch.object(
            build_ndsrecomp,
            "sha1",
            return_value=kirby_runtime_seeds.ROM_SHA1,
        ):
            specs = build_ndsrecomp.bundled_runtime_alias_specs(
                FakeImage(), {0x037F7D1C}
            )
        self.assertEqual([spec.base for spec in specs], [0x027D2914])


class CoverageSeedTests(unittest.TestCase):
    def test_load_seed_file_reads_entries_and_rom_hash(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "seeds.toml"
            path.write_text(
                "\n".join(
                    [
                        "# ROM SHA-1: abc123",
                        "[[entry_point]]",
                        "addr = 0x022B6054",
                        'mode = "thumb"',
                        "[[entry_point]]",
                        "addr = 0x022B606A",
                        'mode = "arm"',
                    ]
                ),
                encoding="utf-8",
            )
            seeds, rom_sha1 = build_ndsrecomp.load_seed_file(path)

        self.assertEqual(seeds, [(0x022B6054, "thumb"), (0x022B606A, "arm")])
        self.assertEqual(rom_sha1, "abc123")

    def test_span_limit_keeps_hottest_spans(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            coverage = Path(folder)
            (coverage / "interpreted-ranges.json").write_text(
                json.dumps(
                    {
                        "arm9": [
                            {
                                "start": "0x02000100",
                                "end": "0x02000110",
                                "mode": "thumb",
                                "entries": 10,
                            },
                            {
                                "start": "0x02000200",
                                "end": "0x02000210",
                                "mode": "arm",
                                "entries": 500,
                            },
                            {
                                "start": "0x03000000",
                                "end": "0x03000010",
                                "mode": "arm",
                                "entries": 9999,
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            spec = make_spec("arm9", "kma_arm9_main", "arm9", 0x02000000, bytes(0x4000))
            added = build_ndsrecomp.merge_span_seeds(coverage, [spec], limit=1)

        self.assertEqual(added, {"kma_arm9_main": 1})
        self.assertIn((0x02000200, "arm"), spec.seeds)
        self.assertNotIn((0x02000100, "thumb"), spec.seeds)

    def test_shared_overlay_only_uses_matching_page_bytes(self) -> None:
        base = 0x022B5E20
        page = 0x022B6000
        captured = bytes([0x5A]) * 0x1000
        captured_sha = hashlib.sha1(captured).hexdigest()[:8]
        with tempfile.TemporaryDirectory() as folder:
            coverage = Path(folder)
            images = coverage / "images"
            images.mkdir()
            (images / f"kma_arm9_{page:08x}_{captured_sha}.bin").write_bytes(captured)
            (coverage / "interpreted-ranges.json").write_text(
                json.dumps(
                    {
                        "arm9": [
                            {
                                "start": f"0x{page + 0x100:08X}",
                                "end": f"0x{page + 0x110:08X}",
                                "mode": "thumb",
                                "entries": 100,
                            },
                            {
                                "start": f"0x{page + 0x1100:08X}",
                                "end": f"0x{page + 0x1110:08X}",
                                "mode": "thumb",
                                "entries": 100,
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            matching = bytearray(0x3000)
            offset = page - base
            matching[offset : offset + 0x1000] = captured
            other = bytearray(0x3000)
            spec_a = make_spec(
                "overlay_05", "kma_arm9_ov05", "arm9", base, bytes(matching)
            )
            spec_b = make_spec(
                "overlay_06", "kma_arm9_ov06", "arm9", base, bytes(other)
            )
            added = build_ndsrecomp.merge_span_seeds(
                coverage, [spec_a, spec_b], limit=10
            )

        self.assertEqual(added, {"kma_arm9_ov05": 1})
        self.assertEqual(spec_a.seeds, [(page + 0x100, "thumb")])
        self.assertEqual(spec_b.seeds, [])


    def test_captured_bank_uses_runtime_page_and_seeds(self) -> None:
        base = 0x02004000
        sha = "abcd1234" + "0" * 32
        with tempfile.TemporaryDirectory() as folder:
            coverage = Path(folder)
            images = coverage / "images"
            seeds = coverage / "seeds"
            images.mkdir()
            seeds.mkdir()
            (images / f"kma_arm9_{base:08x}_{sha[:8]}.bin").write_bytes(
                bytes(range(0x100))
            )
            (images / f"kma_arm9_{base:08x}_{sha[:8]}.toml").write_text(
                "\n".join(
                    [
                        "[program]",
                        'name = "captured"',
                        'id = "kma_arm9_capture"',
                        'cpu = "arm9"',
                        'isa = "armv5te"',
                        f"load_address = 0x{base:08X}",
                        "size = 0x00000100",
                        f"entry_pc = 0x{base + 0x10:08X}",
                    ]
                ),
                encoding="utf-8",
            )
            (seeds / f"kma_arm9_{base:08x}_{sha[:8]}.toml").write_text(
                "\n".join(
                    [
                        "# ROM SHA-1: abc123",
                        "[[entry_point]]",
                        f"addr = 0x{base + 0x10:08X}",
                        'mode = "thumb"',
                        "[[entry_point]]",
                        f"addr = 0x{base + 0x20:08X}",
                        'mode = "arm"',
                    ]
                ),
                encoding="utf-8",
            )
            fixed = make_spec(
                "arm9", "kma_arm9_main", "arm9", 0x02000000, bytes(0x8000)
            )
            specs = build_ndsrecomp.coverage_captured_specs(
                coverage, [fixed], "abc123"
            )

        self.assertEqual(len(specs), 1)
        spec = specs[0]
        self.assertEqual(spec.base, base)
        self.assertEqual(spec.cpu, "arm9")
        self.assertEqual(spec.entry, base + 0x10)
        self.assertEqual(spec.seeds, [(base + 0x10, "thumb"), (base + 0x20, "arm")])
        self.assertTrue(spec.bank.startswith("kma_cap_arm9_"))

    def test_captured_bank_skips_identical_fixed_bytes(self) -> None:
        base = 0x02004000
        blob = bytes(range(0x100))
        sha = hashlib.sha1(blob).hexdigest()
        with tempfile.TemporaryDirectory() as folder:
            coverage = Path(folder)
            (coverage / "images").mkdir()
            (coverage / "seeds").mkdir()
            (coverage / "images" / f"kma_arm9_{base:08x}_{sha[:8]}.bin").write_bytes(
                blob
            )
            (coverage / "images" / f"kma_arm9_{base:08x}_{sha[:8]}.toml").write_text(
                "\n".join(
                    [
                        "[program]",
                        'cpu = "arm9"',
                        'isa = "armv5te"',
                        f"load_address = 0x{base:08X}",
                        "size = 0x00000100",
                        f"entry_pc = 0x{base:08X}",
                    ]
                ),
                encoding="utf-8",
            )
            (coverage / "seeds" / f"kma_arm9_{base:08x}_{sha[:8]}.toml").write_text(
                "\n".join(
                    [
                        "[[entry_point]]",
                        f"addr = 0x{base:08X}",
                        'mode = "arm"',
                    ]
                ),
                encoding="utf-8",
            )
            fixed = make_spec(
                "arm9", "kma_arm9_main", "arm9", 0x02000000, bytes(0x4000) + blob
            )
            specs = build_ndsrecomp.coverage_captured_specs(
                coverage, [fixed], ""
            )

        self.assertEqual(specs, [])


if __name__ == "__main__":
    unittest.main()
