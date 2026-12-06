"""Address-only entry seeds for decoded compressed overlays.

Generated from matching captured pages; contains no game bytes.
"""

from __future__ import annotations

import base64
import struct
import zlib

_BLOBS = {
    27: (
        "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"
    ),
}


def seeds(overlay_id: int) -> list[tuple[int, str]]:
    blob = _BLOBS.get(overlay_id)
    if not blob:
        return []
    raw = zlib.decompress(base64.b64decode(blob))
    out: list[tuple[int, str]] = []
    for (value,) in struct.iter_unpack("<I", raw):
        thumb = bool(value & 0x80000000)
        out.append((value & 0x7FFFFFFF, "thumb" if thumb else "arm"))
    return out
