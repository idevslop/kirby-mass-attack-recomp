#!/usr/bin/env python3
"""Read a Nintendo DS ROM's metadata without extracting game data.

Usage:
    python tools/inspect_nds.py "Kirby Mass Attack (USA).nds"
    python tools/inspect_nds.py "Kirby Mass Attack (USA).nds" --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def u64(data: bytes, offset: int) -> int:
    return struct.unpack_from("<Q", data, offset)[0]


def read_header(path: Path) -> dict:
    with path.open("rb") as f:
        header = f.read(0x200)

    if len(header) < 0x200:
        raise ValueError("file is smaller than an NDS header")

    title = header[0x00:0x0C].split(b"\0", 1)[0].decode("ascii", "replace")
    game_code = header[0x0C:0x10].decode("ascii", "replace")
    maker_code = header[0x10:0x12].decode("ascii", "replace")

    rom_size = u32(header, 0x80)
    header_size = u32(header, 0x84)
    arm9_offset, arm9_entry, arm9_ram, arm9_size = struct.unpack_from(
        "<IIII", header, 0x20
    )
    arm7_offset, arm7_entry, arm7_ram, arm7_size = struct.unpack_from(
        "<IIII", header, 0x30
    )
    fnt_offset, fnt_size, fat_offset, fat_size = struct.unpack_from(
        "<IIII", header, 0x40
    )
    overlay_offset, overlay_size = struct.unpack_from("<II", header, 0x50)
    banner_offset = u32(header, 0x68)

    with path.open("rb") as f:
        f.seek(fat_offset)
        fat = f.read(fat_size)

    def file_size(file_id: int) -> int:
        pos = file_id * 8
        if pos + 8 > len(fat):
            return 0
        start, end = struct.unpack_from("<II", fat, pos)
        return max(0, end - start)

    overlays = []
    with path.open("rb") as f:
        f.seek(overlay_offset)
        table = f.read(overlay_size)

    for entry in range(overlay_size // 32):
        offset = entry * 32
        if offset + 32 > len(table):
            break
        (
            overlay_id,
            ram_address,
            ram_size,
            bss_size,
            _init_start,
            _init_end,
            file_id,
            _flags,
        ) = struct.unpack_from("<IIIIIIII", table, offset)
        overlays.append(
            {
                "id": overlay_id,
                "ram_address": ram_address,
                "ram_size": ram_size,
                "bss_size": bss_size,
                "file_id": file_id,
                "file_size": file_size(file_id),
            }
        )

    return {
        "file": path.name,
        "size": path.stat().st_size,
        "title": title,
        "game_code": game_code,
        "maker_code": maker_code,
        "unit_code": header[0x12],
        "encryption_seed": header[0x13],
        "rom_size": rom_size,
        "header_size": header_size,
        "arm9": {
            "offset": arm9_offset,
            "entry": arm9_entry,
            "ram_address": arm9_ram,
            "size": arm9_size,
        },
        "arm7": {
            "offset": arm7_offset,
            "entry": arm7_entry,
            "ram_address": arm7_ram,
            "size": arm7_size,
        },
        "filesystem": {
            "fnt_offset": fnt_offset,
            "fnt_size": fnt_size,
            "fat_offset": fat_offset,
            "fat_size": fat_size,
        },
        "overlays": {
            "offset": overlay_offset,
            "table_size": overlay_size,
            "count": len(overlays),
            "ram_size": sum(item["ram_size"] for item in overlays),
            "file_size": sum(item["file_size"] for item in overlays),
            "items": overlays,
        },
        "banner_offset": banner_offset,
    }


def human_size(value: int) -> str:
    if value >= 1024 * 1024:
        return f"{value / (1024 * 1024):.2f} MiB"
    if value >= 1024:
        return f"{value / 1024:.1f} KiB"
    return f"{value} bytes"


def print_report(info: dict, sha256: str | None = None) -> None:
    print(f"{info['title']} ({info['game_code']})")
    print(f"  file       {info['file']}  {human_size(info['size'])}")
    print(f"  maker      {info['maker_code']}  unit={info['unit_code']}  seed={info['encryption_seed']}")
    print(f"  ROM size   {human_size(info['rom_size'])}")
    print(f"  ARM9       0x{info['arm9']['size']:X}  entry 0x{info['arm9']['entry']:08X}  RAM 0x{info['arm9']['ram_address']:08X}")
    print(f"  ARM7       0x{info['arm7']['size']:X}  entry 0x{info['arm7']['entry']:08X}  RAM 0x{info['arm7']['ram_address']:08X}")
    print(f"  overlays   {info['overlays']['count']}  RAM 0x{info['overlays']['ram_size']:X}  files 0x{info['overlays']['file_size']:X}")
    print(f"  guest code ~0x{info['arm9']['size'] + info['overlays']['ram_size']:X}")
    if sha256:
        print(f"  sha256     {sha256}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path, help="path to a .nds/.srl dump")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a report")
    parser.add_argument("--sha256", action="store_true", help="also compute the file hash")
    args = parser.parse_args()

    if not args.rom.is_file():
        parser.error(f"file not found: {args.rom}")

    info = read_header(args.rom)

    sha256 = None
    if args.sha256:
        digest = hashlib.sha256()
        with args.rom.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(chunk)
        sha256 = digest.hexdigest()

    if args.json:
        payload = dict(info)
        if sha256:
            payload["sha256"] = sha256
        print(json.dumps(payload, indent=2))
    else:
        print_report(info, sha256=sha256)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
