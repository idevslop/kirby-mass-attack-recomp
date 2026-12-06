#!/usr/bin/env python3
"""Render the Inno Setup wizard artwork from the launcher branding.

    python tools/render_installer_art.py

Writes assets/installer/wizard-large.png (164:314), its @2x variant,
and square small images for the upper-right corner. The palette matches
tools/launcher_ui.py so the installer feels like the launcher without
shipping a second UI framework.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SYMBOL = ROOT / "assets" / "branding" / "kirby-mass-attack-symbol.png"
DEFAULT_OUT = ROOT / "assets" / "installer"

BG = "#0b0b0b"
PANEL = "#111111"
LINE = "#2a2a2a"
INK = "#f2f2f2"
DIM = "#a8a8a8"
FAINT = "#6f6f6f"

LARGE = (410, 785)
SMALL = (128, 128)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    names = (
        ("consolab.ttf", "CascadiaMono-Bold.ttf", "DejaVuSansMono-Bold.ttf")
        if bold
        else ("consola.ttf", "CascadiaMono.ttf", "DejaVuSansMono.ttf")
    )
    for name in names:
        for base in (Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype")):
            candidate = base / name
            if candidate.is_file():
                return ImageFont.truetype(str(candidate), size)
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _center_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    center_x: float,
    top: float,
    font: ImageFont.FreeTypeFont,
    fill: str,
) -> None:
    left, _, right, _ = draw.textbbox((0, 0), text, font=font)
    draw.text((center_x - (right - left) / 2 - left, top), text, font=font, fill=fill)


def _right_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    right: float,
    top: float,
    font: ImageFont.FreeTypeFont,
    fill: str,
) -> None:
    left, _, end, _ = draw.textbbox((0, 0), text, font=font)
    draw.text((right - (end - left) - left, top), text, font=font, fill=fill)


def _logo(size: int) -> Image.Image:
    mark = Image.open(SYMBOL).convert("RGBA")
    return mark.resize((size, size), Image.LANCZOS)


def render_large(scale: int) -> Image.Image:
    width, height = LARGE[0] * scale, LARGE[1] * scale
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)

    def s(value: float) -> float:
        return value * scale

    draw.rounded_rectangle(
        (s(28), s(36), s(382), s(610)),
        radius=s(6),
        fill=PANEL,
        outline=LINE,
        width=max(1, scale),
    )
    mark = _logo(int(s(220)))
    image.paste(mark, (int(s(95)), int(s(64))), mark)

    _center_text(draw, "KIRBY MASS ATTACK", s(205), s(306), _font(s(28), True), INK)
    _center_text(draw, "RECOMP", s(205), s(344), _font(s(18), True), DIM)
    _center_text(
        draw,
        "Nintendo DS / native static recompilation",
        s(205),
        s(378),
        _font(s(11)),
        FAINT,
    )

    draw.line((s(66), s(426), s(344), s(426)), fill=LINE, width=max(1, scale))
    _center_text(draw, "WINDOWS / X64", s(205), s(444), _font(s(10)), FAINT)
    _center_text(draw, "SETUP", s(205), s(468), _font(s(10)), FAINT)

    _center_text(
        draw,
        "IDEVSLOP / OS",
        s(205),
        s(742),
        _font(s(10)),
        FAINT,
    )
    return image


def render_small(scale: int) -> Image.Image:
    size = SMALL[0] * scale
    image = Image.new("RGB", (size, size), BG)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (2 * scale, 2 * scale, size - 2 * scale, size - 2 * scale),
        radius=5 * scale,
        fill=PANEL,
        outline=LINE,
        width=max(1, scale),
    )
    mark = _logo(int(100 * scale))
    offset = (size - int(100 * scale)) // 2
    image.paste(mark, (offset, offset), mark)
    return image


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    jobs = (
        ("wizard-large.png", render_large(1)),
        ("wizard-large@2x.png", render_large(2)),
        ("wizard-small.png", render_small(1)),
        ("wizard-small@2x.png", render_small(2)),
    )
    for name, image in jobs:
        path = args.out / name
        image.save(path, "PNG", optimize=True)
        print(f"{path.relative_to(ROOT)}: {image.width}x{image.height}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
