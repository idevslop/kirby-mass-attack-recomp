#!/usr/bin/env python3
"""Regenerate tools/kirby_overlay_seeds.py from a local coverage corpus.

This is a development tool, not part of a player build. Overlays 5-50 share one
load base, so an address-only span cannot name a generation by itself. The
build's `merge_span_seeds` / `merge_generation_seeds` qualify each seed with the
captured page SHA, then attach it to the overlay whose bytes match. Running that
logic once here produces an address-only bundle, so a fresh install needs no
coverage run.

The output contains only addresses and modes (never game bytes) and is written
to `tools/kirby_overlay_seeds.py`.

Usage:
    python tools/gen_overlay_seeds.py --rom "Kirby Mass Attack.nds"
    python tools/gen_overlay_seeds.py --coverage-dir path/to/coverage-ingest
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
import sys
import tomllib
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))

from nds_image import NdsImage  # noqa: E402
import build_ndsrecomp as b  # noqa: E402

DEFAULT_ROM = Path("D:/Emulation/roms/nds/Kirby Mass Attack (USA) (En,Fr,Es).nds")
DEFAULT_COVERAGE = (
    Path.home() / "Games" / "Kirby Mass Attack" / "coverage-ingest"
)


def pack(pairs: set[tuple[int, str]]) -> str:
    raw = bytearray()
    for address, mode in sorted(pairs):
        raw += struct.pack(
            "<I", address | (0x80000000 if mode == "thumb" else 0)
        )
    return base64.b64encode(zlib.compress(bytes(raw), 9)).decode("ascii")


def overlay_id(spec: b.ImageSpec) -> int | None:
    if not spec.key.startswith("overlay_"):
        return None
    stem = spec.key.removeprefix("overlay_").removesuffix("_decoded")
    try:
        return int(stem)
    except ValueError:
        return None


def captured_pages(coverage: Path) -> dict[int, list[bytes]]:
    """page address -> captured page bodies (all generations)."""
    pages: dict[int, list[bytes]] = {}
    for config_path in sorted((coverage / "images").glob("kma_arm9_*.toml")):
        image_path = config_path.with_suffix(".bin")
        if not image_path.is_file():
            continue
        try:
            config = tomllib.loads(config_path.read_text(encoding="utf-8"))
            page = int(config["program"]["load_address"])
        except Exception:
            continue
        pages.setdefault(page, []).append(image_path.read_bytes())
    return pages


def page_match(spec: b.ImageSpec, page: int, captured: bytes) -> float:
    offset = page - spec.base
    if offset < 0 or offset + len(captured) > len(spec.data):
        return 0.0
    segment = spec.data[offset : offset + len(captured)]
    equal = sum(1 for left, right in zip(segment, captured) if left == right)
    return equal / len(captured)


def attribute_observed(
    entries: list[dict],
    overlays: list[b.ImageSpec],
    coverage: Path,
) -> tuple[dict[int, set[tuple[int, str]]], int, int]:
    """Attribute each observed PC to one overlay (or none).

    Shared-base overlays cannot be told apart by address. A captured page is
    the generation proof: the overlay whose bytes match that page owns the PC.
    Unique-base overlays can be attributed by range alone.
    """
    pages = captured_pages(coverage)
    base_counts: dict[int, int] = {}
    for spec in overlays:
        base_counts[spec.base] = base_counts.get(spec.base, 0) + 1

    result: dict[int, set[tuple[int, str]]] = {}
    attributed = 0
    skipped = 0
    for entry in entries:
        address = int(entry["pc"]) & ~1
        mode = "thumb" if int(entry.get("thumb", 1)) else "arm"
        page = address & ~0xFFF
        owners: list[b.ImageSpec] = []
        captures = pages.get(page)
        if captures:
            best: b.ImageSpec | None = None
            best_fraction = 0.0
            for spec in overlays:
                if not (spec.base <= address < spec.base + len(spec.data)):
                    continue
                for captured in captures:
                    fraction = page_match(spec, page, captured)
                    if fraction > best_fraction:
                        best, best_fraction = spec, fraction
            if best is not None and best_fraction >= 0.999:
                owners = [best]
        else:
            candidates = [
                spec
                for spec in overlays
                if spec.base <= address < spec.base + len(spec.data)
            ]
            if candidates and base_counts.get(candidates[0].base, 0) == 1:
                owners = candidates
        if not owners:
            skipped += 1
            continue
        for spec in owners:
            overlay = overlay_id(spec)
            if overlay is None:
                continue
            result.setdefault(overlay, set()).add((address, mode))
            attributed += 1
    return result, attributed, skipped


def generate(
    rom: Path, coverage: Path, observed: Path | None = None
) -> dict[int, str]:
    image = NdsImage(str(rom))
    rom_sha1 = hashlib.sha1(image.raw).hexdigest()

    base_specs = [
        b.arm9_spec(image, b.traced_seeds(image, "arm9")),
        b.arm7_spec(image, b.traced_seeds(image, "arm7")),
        b.boot_block_spec(image),
    ]
    base_specs = [spec for spec in base_specs if spec]
    base_specs += b.coverage_alias_specs(
        image, coverage, {spec.base for spec in base_specs}
    )
    base_specs += b.bundled_runtime_alias_specs(
        image, {spec.base for spec in base_specs}
    )

    reserved = b._overlay_table_reserved(image)
    overlays = [
        b.overlay_spec(image, overlay)
        for overlay in image.overlays
        if not overlay.compressed
        and not (reserved.get(overlay.id, 0) & 0x01000000)
    ]
    overlays += b.compressed_overlay_specs(image)
    all_specs = base_specs + overlays

    b.merge_span_seeds(coverage, all_specs, 2000)
    b.merge_generation_seeds(coverage, all_specs, rom_sha1)

    blobs: dict[int, str] = {}
    counts: dict[int, int] = {}
    pairs_by_overlay: dict[int, set[tuple[int, str]]] = {}
    for spec in overlays:
        overlay = overlay_id(spec)
        if overlay is None:
            continue
        low = spec.base
        high = spec.base + len(spec.data)
        pairs = {
            (address, mode)
            for address, mode in spec.seeds
            if low <= address < high
        }
        if pairs:
            pairs_by_overlay[overlay] = pairs

    # Development runs can hand over the exact Tier-3 entry points they saw.
    # These are addresses/modes only; the bytes still come from the ROM.
    # Shared-base overlays are attributed by captured-page bytes, never by
    # address alone.
    if observed and observed.is_file():
        entries = json.loads(observed.read_text(encoding="utf-8"))
        attributed, added, skipped = attribute_observed(entries, overlays, coverage)
        for overlay, pairs in attributed.items():
            bucket = pairs_by_overlay.setdefault(overlay, set())
            new = pairs - bucket
            bucket |= pairs
            added += len(new)
        print(
            f"observed seeds: attributed={len(attributed)} "
            f"new={added} skipped={skipped}",
            flush=True,
        )

    for overlay, pairs in sorted(pairs_by_overlay.items()):
        blobs[overlay] = pack(pairs)
        counts[overlay] = len(pairs)
        print(f"ov{overlay:02d}: seeds={len(pairs)}", flush=True)

    # The overlay 26 cinematic loop at 0x022B6CD6 is a branch target inside the
    # function seeded at 0x022B6CCE. If the bundle loses that entry the loop
    # silently falls back to the interpreter.
    raw = zlib.decompress(base64.b64decode(blobs[26]))
    addresses = {value & 0x7FFFFFFF for (value,) in struct.iter_unpack("<I", raw)}
    if 0x022B6CCE not in addresses:
        raise SystemExit("overlay 26 is missing required seed 0x022B6CCE")

    print(f"total seeds: {sum(counts.values())}", flush=True)
    return blobs


def render(blobs: dict[int, str]) -> str:
    lines = [
        '"""Address-only entry seeds for ARM9 overlays (static + decoded).',
        "",
        "Generated from generation-qualified captured pages; contains no game",
        "bytes. Overlays share a load base, so the generator uses the build's",
        "captured-page SHA qualification to attribute each seed.",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "import base64",
        "import struct",
        "import zlib",
        "",
        "_BLOBS = {",
    ]
    for overlay, blob in sorted(blobs.items()):
        lines.append(f"    {overlay}: (")
        for index in range(0, len(blob), 96):
            lines.append(f'        "{blob[index:index + 96]}"')
        lines.append("    ),")
    lines += [
        "}",
        "",
        "",
        "def seeds(overlay_id: int) -> list[tuple[int, str]]:",
        "    blob = _BLOBS.get(overlay_id)",
        "    if not blob:",
        "        return []",
        "    raw = zlib.decompress(base64.b64decode(blob))",
        "    out: list[tuple[int, str]] = []",
        "    for (value,) in struct.iter_unpack(\"<I\", raw):",
        "        thumb = bool(value & 0x80000000)",
        "        out.append((value & 0x7FFFFFFF, \"thumb\" if thumb else \"arm\"))",
        "    return out",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, default=DEFAULT_ROM)
    parser.add_argument(
        "--coverage-dir", type=Path, default=DEFAULT_COVERAGE
    )
    parser.add_argument(
        "--observed",
        type=Path,
        default=None,
        help="optional JSON list of Tier-3 PCs seen in a development run",
    )
    parser.add_argument(
        "--out", type=Path, default=TOOLS / "kirby_overlay_seeds.py"
    )
    args = parser.parse_args(argv)
    if not args.rom.is_file():
        raise SystemExit(f"ROM not found: {args.rom}")
    if not args.coverage_dir.is_dir():
        raise SystemExit(f"coverage corpus not found: {args.coverage_dir}")
    blobs = generate(args.rom, args.coverage_dir, args.observed)
    args.out.write_text(render(blobs), encoding="utf-8", newline="\n")
    print(f"wrote {args.out} ({args.out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
