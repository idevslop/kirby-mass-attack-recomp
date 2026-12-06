#!/usr/bin/env python3
"""Materialize the runtime-decompressed ARM9 boot block from a cartridge ROM.

Kirby Mass Attack's ARM9 image ends with a backward-LZ descriptor. At boot the
game expands that stream in place, overwriting most of the ARM9 image and
extending past it. The expanded block contains code that only exists at runtime
and was previously obtained by playing the game at low speed and capturing
coverage. This tool reproduces it deterministically from the player's own ROM.

Usage:
    python tools/materialize_boot.py "Kirby Mass Attack.nds"
    python tools/materialize_boot.py rom.nds --out work/materialize/boot.bin
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

from nds_image import NdsImage  # noqa: E402
from nds_lz import decompress_at  # noqa: E402


def materialize(rom: Path) -> tuple[int, bytes]:
    image = NdsImage(rom)
    arm9 = image.arm9_data
    p = image.arm9_base + len(arm9)
    block, start, data = decompress_at(arm9, image.arm9_base, p)
    return start, data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--out", type=Path, help="write the expanded block here")
    args = parser.parse_args(argv)

    start, data = materialize(args.rom)
    print(f"ROM:   {args.rom}")
    print(f"start: 0x{start:08X}")
    print(f"size:  0x{len(data):X} ({len(data)} bytes)")
    print(f"end:   0x{start + len(data):08X}")
    print(f"sha1:  {hashlib.sha1(data).hexdigest()}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(data)
        print(f"wrote: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
