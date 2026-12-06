"""Backward LZ77 used by Kirby Mass Attack's ARM9 boot loader.

The decompressor lives at ARM9 0x02000950. It reads a compressed stream
backwards and writes the output backwards, which is why the destination is
filled from its high address down to its low address.

Format
------
At ``P - 8`` (P is the destination start):

    u32 w1 = (header_len << 24) | (P - src_start)
    u32 w2 = destination_size

so::

    src_start = P - (w1 & 0xFFFFFF)
    src_end   = P - (w1 >> 24)
    dest      = [P, P + w2)

The stream is a flag byte (8 tokens, MSB first) followed by either a literal
byte or a 16-bit back-reference token ``(b1 << 8) | b2``::

    length   = (b1 >> 4) + 3          # 3..18
    distance = (((b1 & 0x0F) << 8) | b2) + 3   # 3..4098

This module is pure Python and has no ROM-specific knowledge.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class BackwardLzBlock:
    p: int
    w1: int
    w2: int

    @property
    def header_len(self) -> int:
        return (self.w1 >> 24) & 0xFF

    @property
    def src_start(self) -> int:
        return self.p - (self.w1 & 0xFFFFFF)

    @property
    def src_end(self) -> int:
        return self.p - self.header_len

    @property
    def src_size(self) -> int:
        return self.src_end - self.src_start

    @property
    def dest_size(self) -> int:
        return self.w2


def read_block_header(image: bytes, base: int, p: int) -> BackwardLzBlock:
    """Read the 8-byte descriptor immediately before ``p``."""
    off = p - base - 8
    if off < 0 or off + 8 > len(image):
        raise ValueError(f"descriptor for 0x{p:08X} is outside the image")
    w1, w2 = struct.unpack_from("<II", image, off)
    return BackwardLzBlock(p=p, w1=w1, w2=w2)


def decompress(image: bytes, base: int, block: BackwardLzBlock) -> tuple[int, bytes]:
    """Decompress one block from ``image`` (a guest memory snapshot).

    The stream is expanded **in place**: the output occupies
    ``[src_start, P + w2)``. ``w2`` is the distance from ``P`` to the end of
    the output, not the output size. The output size is therefore
    ``(P + w2) - src_start``.

    Returns ``(output_start_address, output_bytes)``.
    """
    lo = base
    hi = base + len(image)
    if not (lo <= block.src_start < block.src_end <= hi):
        raise ValueError(
            f"source [0x{block.src_start:08X},0x{block.src_end:08X}) "
            f"outside image [0x{lo:08X},0x{hi:08X})"
        )
    out_end = block.p + block.dest_size
    size = out_end - block.src_start
    if size <= 0:
        raise ValueError("non-positive output size")
    out = bytearray(size)
    si = block.src_end
    di = size
    start = block.src_start
    img = image

    while si > start:
        si -= 1
        flags = img[si - lo]
        for _ in range(8):
            if si <= start:
                break
            if flags & 0x80:
                if si - 2 < start:
                    si = start
                    break
                si -= 1
                b1 = img[si - lo]
                si -= 1
                b2 = img[si - lo]
                length = (b1 >> 4) + 3
                distance = (((b1 & 0x0F) << 8) | b2) + 3
                for _ in range(length):
                    if di <= 0:
                        break
                    di -= 1
                    src = di + distance
                    out[di] = out[src] if src < size else 0
            else:
                si -= 1
                di -= 1
                out[di] = img[si - lo]
            flags = (flags << 1) & 0xFF
    if di != 0:
        raise ValueError(f"stream ended with {di} output bytes unwritten")
    return block.src_start, bytes(out)


def decompress_at(image: bytes, base: int, p: int) -> tuple[BackwardLzBlock, int, bytes]:
    block = read_block_header(image, base, p)
    start, data = decompress(image, base, block)
    return block, start, data
