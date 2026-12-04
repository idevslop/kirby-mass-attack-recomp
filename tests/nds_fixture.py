#!/usr/bin/env python3
"""Build small synthetic NDS images for the Python tests."""

from __future__ import annotations

import struct
from pathlib import Path


def align(value: int, alignment: int) -> int:
    return (value + alignment - 1) & ~(alignment - 1)


def build_fnt(names: list[str]) -> tuple[bytes, dict[str, int]]:
    """Build a root-only FNT for the given file names."""
    entries_offset = 8
    body = bytearray()
    ids: dict[str, int] = {}
    for index, name in enumerate(names):
        encoded = name.encode("ascii")
        body.append(len(encoded))
        body.extend(encoded)
        ids[name] = index
    body.append(0)

    fnt = bytearray(struct.pack("<IHH", entries_offset, 0, 0))
    fnt.extend(body)
    fnt.extend(b"\0" * (align(len(fnt), 0x20) - len(fnt)))
    return bytes(fnt), ids


def build_fnt_with_folder(
    root_files: list[str], folder_name: str, folder_files: list[str]
) -> tuple[bytes, dict[str, int]]:
    """Build an FNT with one subfolder to exercise inline folder IDs."""
    folder_id = 0xF001
    ids: dict[str, int] = {}

    root_body = bytearray()
    for index, name in enumerate(root_files):
        encoded = name.encode("ascii")
        root_body.append(len(encoded))
        root_body.extend(encoded)
        ids[name] = index
    encoded_folder = folder_name.encode("ascii")
    root_body.append(0x80 | len(encoded_folder))
    root_body.extend(encoded_folder)
    root_body.extend(struct.pack("<H", folder_id))
    root_body.append(0)

    root_entries = 0x10
    folder_header = 8
    folder_entries = align(root_entries + len(root_body), 0x10)

    folder_body = bytearray()
    first_folder_file = len(root_files)
    for index, name in enumerate(folder_files):
        encoded = name.encode("ascii")
        folder_body.append(len(encoded))
        folder_body.extend(encoded)
        ids[f"{folder_name}/{name}"] = first_folder_file + index
    folder_body.append(0)

    fnt = bytearray(0x80)
    struct.pack_into("<IHH", fnt, 0, root_entries, 0, 0)
    struct.pack_into("<IHH", fnt, folder_header, folder_entries, first_folder_file, 0xF000)
    fnt[root_entries : root_entries + len(root_body)] = root_body
    fnt[folder_entries : folder_entries + len(folder_body)] = folder_body
    return bytes(fnt[: align(folder_entries + len(folder_body), 0x20)]), ids


def build_rom(
    path: Path,
    *,
    arm9: bytes = b"",
    arm7: bytes = b"",
    arm9_ram: int = 0x02000000,
    arm9_entry: int | None = None,
    arm7_ram: int = 0x02380000,
    arm7_entry: int | None = None,
    files: list[bytes] | None = None,
    fnt: bytes = b"",
    overlays: list[tuple[int, int, int, int, int, int, int, int]] | None = None,
) -> None:
    files = files or []
    overlays = overlays or []
    arm9_entry = arm9_entry if arm9_entry is not None else arm9_ram
    arm7_entry = arm7_entry if arm7_entry is not None else arm7_ram

    header = bytearray(0x200)
    header[0x00:0x0C] = b"TESTGAME\0\0\0\0"
    header[0x0C:0x10] = b"TSTE"
    header[0x10:0x12] = b"01"

    data = bytearray()
    cursor = 0x200

    arm9_offset = cursor
    data.extend(arm9)
    cursor = 0x200 + len(data)
    arm7_offset = align(cursor, 0x10)
    data.extend(b"\0" * (arm7_offset - cursor))
    data.extend(arm7)
    cursor = 0x200 + len(data)

    file_ranges: list[tuple[int, int]] = []
    for blob in files:
        cursor = 0x200 + align(len(data), 0x10)
        data.extend(b"\0" * (cursor - (0x200 + len(data))))
        start = cursor
        data.extend(blob)
        file_ranges.append((start, start + len(blob)))
        cursor = 0x200 + len(data)

    fnt_offset = 0x200 + align(len(data), 0x10)
    data.extend(b"\0" * (fnt_offset - (0x200 + len(data))))
    data.extend(fnt)
    fat_offset = 0x200 + align(len(data), 0x10)
    data.extend(b"\0" * (fat_offset - (0x200 + len(data))))
    fat = bytearray()
    for start, end in file_ranges:
        fat.extend(struct.pack("<II", start, end))
    data.extend(fat)
    ovt_offset = 0x200 + align(len(data), 0x10)
    data.extend(b"\0" * (ovt_offset - (0x200 + len(data))))
    ovt = bytearray()
    for overlay in overlays:
        ovt.extend(struct.pack("<IIIIIIII", *overlay))
    data.extend(ovt)

    struct.pack_into("<IIII", header, 0x20, arm9_offset, arm9_entry, arm9_ram, len(arm9))
    struct.pack_into("<IIII", header, 0x30, arm7_offset, arm7_entry, arm7_ram, len(arm7))
    struct.pack_into("<IIII", header, 0x40, fnt_offset, len(fnt), fat_offset, len(fat))
    struct.pack_into("<II", header, 0x50, ovt_offset, len(ovt))
    struct.pack_into("<I", header, 0x80, 0x200 + len(data))
    struct.pack_into("<I", header, 0x84, 0x200)

    path.write_bytes(bytes(header) + bytes(data))
