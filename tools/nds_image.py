#!/usr/bin/env python3
"""Read Nintendo DS images without extracting or writing game data.

`inspect_nds.py` answers "what is in this header?". This module goes one
level deeper: the FAT, the filename table, and the ARM9 overlay table. It is
used by the boot tracer and by the tests, and it keeps every read in memory
so nothing derived from the ROM is written to disk.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

from inspect_nds import read_header

MAIN_RAM_BASE = 0x02000000
MAIN_RAM_END = 0x02400000
SHARED_WRAM_BASE = 0x03000000
SHARED_WRAM_END = 0x03008000
ARM7_WRAM_BASE = 0x03800000
ARM7_WRAM_END = 0x03810000
PALETTE_BASE = 0x05000000
VRAM_BASE = 0x06000000
OAM_BASE = 0x07000000
IO_BASE = 0x04000000
IO_END = 0x05000000
BIOS_ARM9_BASE = 0xFFFF0000


@dataclass(frozen=True)
class FatEntry:
    file_id: int
    start: int
    end: int

    @property
    def size(self) -> int:
        return max(0, self.end - self.start)


@dataclass(frozen=True)
class Overlay:
    id: int
    ram_address: int
    ram_size: int
    bss_size: int
    init_start: int
    init_end: int
    file_id: int
    flags: int
    file_size: int
    path: str | None
    compressed: bool


@dataclass(frozen=True)
class Region:
    name: str
    base: int
    end: int

    def contains(self, address: int) -> bool:
        return self.base <= address < self.end


class NdsImage:
    """A parsed NDS image backed by one in-memory copy of the file."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        self.raw = self.path.read_bytes()
        self.header = read_header(self.path)
        self.fat = self._read_fat()
        self.paths = self._read_fnt()
        self.overlays = self._read_overlays()
        self._file_cache: dict[int, bytes] = {}

    # -- header helpers -------------------------------------------------

    @property
    def title(self) -> str:
        return self.header["title"]

    @property
    def game_code(self) -> str:
        return self.header["game_code"]

    @property
    def arm9_base(self) -> int:
        return int(self.header["arm9"]["ram_address"])

    @property
    def arm9_data(self) -> bytes:
        return self.read_rom_range(
            int(self.header["arm9"]["offset"]), int(self.header["arm9"]["size"])
        )

    @property
    def arm7_base(self) -> int:
        return int(self.header["arm7"]["ram_address"])

    @property
    def arm7_data(self) -> bytes:
        return self.read_rom_range(
            int(self.header["arm7"]["offset"]), int(self.header["arm7"]["size"])
        )

    def read_rom_range(self, offset: int, size: int) -> bytes:
        if offset < 0 or size < 0 or offset + size > len(self.raw):
            raise ValueError(f"ROM range 0x{offset:X}+0x{size:X} is out of bounds")
        return self.raw[offset : offset + size]

    # -- filesystem -----------------------------------------------------

    def _read_fat(self) -> list[FatEntry]:
        offset = int(self.header["filesystem"]["fat_offset"])
        size = int(self.header["filesystem"]["fat_size"])
        table = self.read_rom_range(offset, size)
        entries: list[FatEntry] = []
        for index in range(len(table) // 8):
            start, end = struct.unpack_from("<II", table, index * 8)
            entries.append(FatEntry(index, start, end))
        return entries

    def _read_fnt(self) -> dict[int, str]:
        offset = int(self.header["filesystem"]["fnt_offset"])
        size = int(self.header["filesystem"]["fnt_size"])
        fnt = self.read_rom_range(offset, size)
        paths: dict[int, str] = {}

        def visit(folder_id: int, prefix: str, depth: int, seen: set[int]) -> None:
            if depth > 24 or folder_id in seen:
                return
            seen.add(folder_id)

            header_offset = 8 * (folder_id & 0xFFF)
            if header_offset + 8 > len(fnt):
                return
            entries_offset, first_file_id = struct.unpack_from("<IH", fnt, header_offset)
            if entries_offset >= len(fnt):
                return

            position = entries_offset
            file_index = 0
            while position < len(fnt):
                control = fnt[position]
                position += 1
                if control == 0:
                    break

                length = control & 0x7F
                is_folder = bool(control & 0x80)
                if length == 0 or position + length > len(fnt):
                    break
                name = fnt[position : position + length].decode("latin-1", "replace")
                position += length

                if is_folder:
                    if position + 2 > len(fnt):
                        break
                    (sub_folder_id,) = struct.unpack_from("<H", fnt, position)
                    position += 2
                    visit(sub_folder_id, f"{prefix}{name}/", depth + 1, seen)
                else:
                    paths[first_file_id + file_index] = f"{prefix}{name}"
                    file_index += 1

        visit(0xF000, "", 0, set())
        return paths

    def file_entry(self, file_id: int) -> FatEntry | None:
        if 0 <= file_id < len(self.fat):
            return self.fat[file_id]
        return None

    def file_size(self, file_id: int) -> int:
        entry = self.file_entry(file_id)
        return entry.size if entry else 0

    def file_path(self, file_id: int) -> str | None:
        return self.paths.get(file_id)

    def read_file(self, file_id: int) -> bytes:
        cached = self._file_cache.get(file_id)
        if cached is not None:
            return cached
        entry = self.file_entry(file_id)
        if entry is None:
            return b""
        start = min(entry.start, len(self.raw))
        end = min(entry.end, len(self.raw))
        data = self.raw[start:end] if end >= start else b""
        self._file_cache[file_id] = data
        return data

    # -- overlays -------------------------------------------------------

    def _read_overlays(self) -> list[Overlay]:
        offset = int(self.header["overlays"]["offset"])
        size = int(self.header["overlays"]["table_size"])
        table = self.read_rom_range(offset, size)
        overlays: list[Overlay] = []
        for index in range(len(table) // 32):
            (
                overlay_id,
                ram_address,
                ram_size,
                bss_size,
                init_start,
                init_end,
                file_id,
                flags,
            ) = struct.unpack_from("<IIIIIIII", table, index * 32)
            overlays.append(
                Overlay(
                    id=overlay_id,
                    ram_address=ram_address,
                    ram_size=ram_size,
                    bss_size=bss_size,
                    init_start=init_start,
                    init_end=init_end,
                    file_id=file_id,
                    flags=flags,
                    file_size=self.file_size(file_id),
                    path=self.file_path(file_id),
                    compressed=bool(flags & 1),
                )
            )
        return overlays

    def overlay_init_pointers(self, overlay: Overlay) -> list[int]:
        """Return the static-initializer function pointers for an overlay.

        The pointers live in the unpacked overlay image, at RAM offsets given
        by the overlay table. Compressed overlays are not decoded here.
        """
        if overlay.compressed or overlay.init_end <= overlay.init_start:
            return []
        data = self.read_file(overlay.file_id)
        low = overlay.init_start - overlay.ram_address
        high = overlay.init_end - overlay.ram_address
        if low < 0 or high > len(data) or (high - low) % 4:
            return []
        count = (high - low) // 4
        return list(struct.unpack_from(f"<{count}I", data, low))

    def overlay_bytes(self, overlay: Overlay) -> bytes:
        return self.read_file(overlay.file_id)

    def overlay_read_u32(self, overlay: Overlay, address: int) -> int | None:
        offset = address - overlay.ram_address
        data = self.read_file(overlay.file_id)
        if 0 <= offset <= len(data) - 4:
            return struct.unpack_from("<I", data, offset)[0]
        return None


def classify_address(value: int, arm9: tuple[int, int], arm7: tuple[int, int]) -> str:
    """Name the region a 32-bit literal points into."""
    arm9_base, arm9_size = arm9
    arm7_base, arm7_size = arm7
    if arm9_base <= value < arm9_base + arm9_size:
        return f"arm9+0x{value - arm9_base:X}"
    if arm7_base <= value < arm7_base + arm7_size:
        return f"arm7+0x{value - arm7_base:X}"
    if MAIN_RAM_BASE <= value < MAIN_RAM_END:
        return "main-ram"
    if SHARED_WRAM_BASE <= value < SHARED_WRAM_END:
        return "shared-wram"
    if ARM7_WRAM_BASE <= value < ARM7_WRAM_END:
        return "arm7-wram"
    if IO_BASE <= value < IO_END:
        return "io"
    if PALETTE_BASE <= value < PALETTE_BASE + 0x800:
        return "palette"
    if VRAM_BASE <= value < VRAM_BASE + 0xA4000:
        return "vram"
    if OAM_BASE <= value < OAM_BASE + 0x800:
        return "oam"
    if value >= BIOS_ARM9_BASE:
        return "bios"
    return "value"
