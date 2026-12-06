#!/usr/bin/env python3
"""Tests for `tools/nds_lz.py` (backward LZ77)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

from nds_lz import BackwardLzBlock, decompress, read_block_header  # noqa: E402


def build_image(stream: bytes, dest_size: int, span: int | None = None,
                p: int = 0x1000) -> bytes:
    """Place ``stream`` before ``p`` and the header at ``p - 8``."""
    src_end = p - 8
    src_start = src_end - len(stream)
    if span is None:
        span = p - src_start
    w2 = dest_size - span
    if w2 <= 0:
        raise ValueError("test stream must expand")
    w1 = (8 << 24) | span
    image = bytearray(p)
    image[src_start:src_end] = stream
    image[p - 8:p - 4] = w1.to_bytes(4, "little")
    image[p - 4:p] = w2.to_bytes(4, "little")
    return bytes(image)


class BackwardLzTests(unittest.TestCase):
    def test_literal_and_back_reference_round_trip(self) -> None:
        # "ABCD" * 16. The last four bytes are literals (D,C,B,A in write
        # order); the remaining 60 bytes are distance-4 back-references.
        dest = b"ABCD" * 16
        full = bytes([0x01, 0x30]) + bytes([0x01, 0xF0]) * 3
        tail = b"ABCD" + b"\x0f"
        stream = full + tail
        image = build_image(stream, len(dest))
        block = read_block_header(image, 0, 0x1000)
        start, out = decompress(image, 0, block)
        self.assertEqual(start, block.src_start)
        self.assertEqual(out, dest)

    def test_output_span_is_span_plus_w2(self) -> None:
        dest = b"ABCD" * 16
        stream = bytes([0x01, 0x30]) + bytes([0x01, 0xF0]) * 3 + b"ABCD" + b"\x0f"
        image = build_image(stream, len(dest))
        block = read_block_header(image, 0, 0x1000)
        expected = (block.p + block.dest_size) - block.src_start
        self.assertEqual(expected, len(dest))
        _, out = decompress(image, 0, block)
        self.assertEqual(len(out), expected)

    def test_undersized_stream_is_rejected(self) -> None:
        block = BackwardLzBlock(p=0x1000, w1=(8 << 24) | 0x20, w2=0x100)
        image = bytearray(0x1000)
        image[0xFDC:0xFF8] = b"\x00" * 0x1C
        with self.assertRaises(ValueError):
            decompress(bytes(image), 0, block)

    def test_rejects_source_outside_image(self) -> None:
        block = BackwardLzBlock(p=0x1000, w1=(8 << 24) | 0x2000, w2=16)
        with self.assertRaises(ValueError):
            decompress(bytes(0x1000), 0, block)


if __name__ == "__main__":
    unittest.main()
