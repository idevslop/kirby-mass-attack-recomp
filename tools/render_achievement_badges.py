#!/usr/bin/env python3
"""Render the original Kirby Mass Attack achievement badges.

The badges are deliberately abstract monochrome marks in the project's
launcher palette. They are not RetroAchievements artwork and contain no
game sprites. Run after editing the achievement list.

    python tools/render_achievement_badges.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "achievements" / "badges"
BG = (11, 11, 11)
PANEL = (17, 17, 17)
LINE = (42, 42, 42)
INK = (242, 242, 242)
DIM = (168, 168, 168)
FAINT = (111, 111, 111)


def font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("CascadiaMono.ttf", "consola.ttf", "segoeuib.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (64, 64), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle((1, 1, 62, 62), outline=LINE)
    return image, draw


def frame(draw: ImageDraw.ImageDraw, label: str | None = None) -> None:
    if label:
        text_font = font(9)
        width = draw.textlength(label, font=text_font)
        draw.rectangle((4, 48, 60, 60), fill=PANEL)
        draw.text((32 - width / 2, 49), label, fill=FAINT, font=text_font)


def fruit(draw: ImageDraw.ImageDraw, x: int, y: int, scale: int = 1) -> None:
    radius = 9 * scale
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=INK)
    draw.rectangle((x - 3 * scale, y - radius - 5 * scale, x + 1, y - radius), fill=INK)
    draw.rectangle((x + 1, y - radius - 8 * scale, x + 12 * scale, y - radius - 4 * scale), fill=DIM)


def medal(draw: ImageDraw.ImageDraw, x: int, y: int, size: int = 18) -> None:
    points = []
    import math

    for index in range(10):
        angle = -math.pi / 2 + index * math.pi / 5
        radius = size if index % 2 == 0 else size * 0.44
        points.append((x + math.cos(angle) * radius, y + math.sin(angle) * radius))
    draw.polygon(points, outline=INK, fill=None)
    draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=INK)


def score_badge(label: str, height: int) -> None:
    image, draw = canvas()
    text_font = font(14 if len(label) <= 3 else 11)
    width = draw.textlength(label, font=text_font)
    draw.text((32 - width / 2, 17), label, fill=INK, font=text_font)
    draw.rectangle((10, 54, 54, 55), fill=LINE)
    for index, scale in enumerate((0.45, 0.7, 1.0, 0.8)):
        bar_height = max(4, int(height * scale))
        x = 14 + index * 10
        draw.rectangle((x, 54 - bar_height, x + 6, 54), fill=INK if index == 2 else DIM)
    frame(draw)
    return image


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    image, draw = canvas()
    fruit(draw, 32, 31)
    frame(draw)
    image.save(OUT / "01-fruitful-journey.png")

    image, draw = canvas()
    fruit(draw, 22, 30, 0.8)
    fruit(draw, 42, 34, 0.8)
    frame(draw)
    image.save(OUT / "02-fruit-feast.png")

    image, draw = canvas()
    medal(draw, 32, 31, 20)
    frame(draw)
    image.save(OUT / "03-every-last-medal.png")

    for name, label, height in (
        ("04-score-attack", "50K", 8),
        ("05-high-score", "100K", 12),
        ("06-score-hunter", "250K", 17),
        ("07-score-master", "500K", 23),
        ("08-score-legend", "1M", 30),
    ):
        score_badge(label, height).save(OUT / f"{name}.png")

    image, draw = canvas()
    draw.polygon(
        [(32, 6), (35, 22), (52, 16), (40, 30), (58, 34), (40, 38), (52, 52), (35, 45), (32, 60), (29, 45), (12, 52), (24, 38), (6, 34), (24, 30), (12, 16), (29, 22)],
        outline=INK,
        fill=None,
    )
    draw.rectangle((29, 24, 35, 42), fill=INK)
    frame(draw)
    image.save(OUT / "09-titan.png")

    image, draw = canvas()
    draw.rectangle((18, 12, 46, 52), outline=INK, width=2)
    draw.rectangle((23, 16, 41, 27), fill=INK)
    draw.rectangle((23, 36, 41, 48), outline=DIM)
    frame(draw)
    image.save(OUT / "10-a-file-of-their-own.png")

    # Set icon, in the launcher's mono style.
    set_icon = Image.new("RGB", (96, 96), BG)
    set_draw = ImageDraw.Draw(set_icon)
    set_draw.rectangle((1, 1, 94, 94), outline=LINE)
    set_draw.text((48, 44), "[K]", fill=INK, font=font(26), anchor="mm")
    set_draw.text((48, 70), "MASS", fill=FAINT, font=font(8), anchor="mm")
    set_icon.save(OUT / "set-icon.png")

    print(f"wrote badges to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
