#!/usr/bin/env python3
"""Render the original Kirby Mass Attack Recomp mark and its app assets.

The mark is an original composition: a rounded five-point star with a tapered
comet trail, a small companion star and a sparkle. It evokes the star-and-comet
iconography of the series without reproducing a character, logo, sprite or other
copyrighted art.

This is a build-time tool. The shipped launcher only loads the generated PNG and
ICO files, and the runner compiles the generated ``window_icon.inc`` array, so
none of this drawing or blurring runs when the app starts.

Run after changing the drawing code:

    python tools/render_logo.py

Outputs are white on transparency (symbol/tile) or white on the project's dark
icon background (ico). The README hero is patched in place by the same script.
"""

from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BRANDING = ROOT / "assets" / "branding"
README = ROOT / "assets" / "readme"
WHITE = (255, 255, 255, 255)
ICON_BG = (11, 11, 11, 255)
BG = (11, 11, 11)
GRID = (25, 25, 25)
SUPERSAMPLE = 4
CANVAS = 1440
# A light blur plus a hard alpha threshold acts as a fillet on the concave
# joints where the comet trail meets the star. It keeps the silhouette
# continuous instead of leaving a sharp hook in the star's lower notch.
SMOOTH_RADIUS = 10

Point = tuple[float, float]


def cubic(p0: Point, p1: Point, p2: Point, p3: Point, t: float) -> Point:
    u = 1.0 - t
    x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
    y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
    return x, y


def rrect(draw: ImageDraw.ImageDraw, box, radius: int, fill) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill)


def star_vertices(
    cx: float, cy: float, outer: float, inner: float, rotation: float = -90.0
) -> list[Point]:
    points: list[Point] = []
    for index in range(10):
        radius = outer if index % 2 == 0 else inner
        angle = math.radians(rotation + index * 36.0)
        points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def draw_star(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    outer: float,
    inner: float,
    rotation: float = -90.0,
    tip: float | None = None,
    notch: float | None = None,
    fill=WHITE,
    radii: dict[int, float] | None = None,
) -> None:
    tip = outer * 0.10 if tip is None else tip
    notch = inner * 0.10 if notch is None else notch
    points = star_vertices(cx, cy, outer, inner, rotation)
    path: list[Point] = []
    count = len(points)
    for index, (x, y) in enumerate(points):
        if radii and index in radii:
            radius = radii[index]
        else:
            radius = tip if index % 2 == 0 else notch
        prev_x, prev_y = points[(index - 1) % count]
        next_x, next_y = points[(index + 1) % count]

        def toward(ax: float, ay: float) -> tuple[float, float, float]:
            dx, dy = ax - x, ay - y
            distance = math.hypot(dx, dy) or 1.0
            return dx / distance, dy / distance, distance

        ux, uy, previous = toward(prev_x, prev_y)
        vx, vy, following = toward(next_x, next_y)
        radius = min(radius, previous * 0.45, following * 0.45)
        start = (x + ux * radius, y + uy * radius)
        end = (x + vx * radius, y + vy * radius)
        # Quadratic fillet through the original vertex, sampled into a
        # polygon so the tip is genuinely rounded instead of capped with a
        # bead.
        for step in range(13):
            t = step / 12
            u = 1.0 - t
            path.append(
                (
                    u * u * start[0] + 2 * u * t * x + t * t * end[0],
                    u * u * start[1] + 2 * u * t * y + t * t * end[1],
                )
            )
    draw.polygon(path, fill=fill)


def draw_sparkle(
    draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, fill=WHITE
) -> None:
    waist = radius * 0.16
    draw.polygon(
        [
            (cx, cy - radius),
            (cx + waist, cy - waist),
            (cx + radius, cy),
            (cx + waist, cy + waist),
            (cx, cy + radius),
            (cx - waist, cy + waist),
            (cx - radius, cy),
            (cx - waist, cy - waist),
        ],
        fill=fill,
    )


def draw_body(draw: ImageDraw.ImageDraw, scale: float = 1.0) -> None:
    """The star and its comet trail, which are smoothed as one silhouette."""
    # Tapered comet trail. A cubic curve from a narrow tail to a wide head,
    # drawn as overlapping discs so the width changes smoothly.
    p0, p1, p2, p3 = (190, 1168), (392, 1112), (500, 879), (695, 772)
    steps = 700
    for step in range(steps + 1):
        t = step / steps
        x, y = cubic(p0, p1, p2, p3, t)
        radius = (8 + 54 * (t**1.7)) * scale
        x *= scale
        y *= scale
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=WHITE)

    # Main star, softly puffed at the tips. The bottom inner notch is rounded
    # more than the others so the comet trail can flow into it without a hook.
    draw_star(
        draw,
        812 * scale,
        646 * scale,
        322 * scale,
        146 * scale,
        rotation=-82.0,
        tip=50 * scale,
        notch=10 * scale,
        radii={5: 70 * scale},
    )


def draw_details(draw: ImageDraw.ImageDraw, scale: float = 1.0) -> None:
    """Small stars stay sharp, so they are drawn after the body smoothing."""
    draw_star(
        draw,
        1084 * scale,
        918 * scale,
        84 * scale,
        36 * scale,
        rotation=-64.0,
        tip=12 * scale,
        notch=4 * scale,
    )
    draw_sparkle(draw, 372 * scale, 452 * scale, 52 * scale)


def draw_mark(draw: ImageDraw.ImageDraw, scale: float = 1.0) -> None:
    """Draw the mark in the canvas's own coordinate space."""
    draw_body(draw, scale)
    draw_details(draw, scale)


def render_mark(size: int = CANVAS) -> Image.Image:
    raw = Image.new("RGBA", (CANVAS * SUPERSAMPLE, CANVAS * SUPERSAMPLE), (0, 0, 0, 0))
    draw_body(ImageDraw.Draw(raw), scale=SUPERSAMPLE)
    alpha = raw.getchannel("A").filter(
        ImageFilter.GaussianBlur(SMOOTH_RADIUS * SUPERSAMPLE)
    )
    raw.putalpha(alpha.point(lambda value: 255 if value >= 128 else 0))
    details = Image.new("RGBA", raw.size, (0, 0, 0, 0))
    draw_details(ImageDraw.Draw(details), scale=SUPERSAMPLE)
    raw.alpha_composite(details)
    bbox = raw.getbbox()
    if not bbox:
        raise RuntimeError("the mark rendered empty")
    mark = raw.crop(bbox)
    target = round(size * 0.90)
    width, height = mark.size
    if width >= height:
        fitted = (target, max(1, round(height * target / width)))
    else:
        fitted = (max(1, round(width * target / height)), target)
    mark = mark.resize(fitted, Image.LANCZOS)
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    image.alpha_composite(mark, ((size - fitted[0]) // 2, (size - fitted[1]) // 2))
    return image


def render_icon(size: int = 512, mark: Image.Image | None = None) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    margin = round(size * 0.055)
    rrect(
        draw,
        (margin, margin, size - margin, size - margin),
        round(size * 0.22),
        ICON_BG,
    )
    base = render_mark(size) if mark is None else mark
    inner = round(size * 0.84)
    inner_mark = base.resize((inner, inner), Image.LANCZOS)
    image.alpha_composite(inner_mark, ((size - inner) // 2, (size - inner) // 2))
    return image


def render_tile(size: int = 1440, mark: Image.Image | None = None) -> Image.Image:
    """Square store/launcher tile: white mark inside the project frame."""
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    inner = round(size * 0.82)
    base = render_mark(inner) if mark is None else mark
    inner_mark = base.resize((inner, inner), Image.LANCZOS)
    image.alpha_composite(inner_mark, ((size - inner) // 2, (size - inner) // 2))
    draw = ImageDraw.Draw(image)
    scale = size / 1440
    line = max(2, round(4 * scale))
    x0, y0 = 46 * scale, 46 * scale
    x1, y1 = size - 46 * scale, size - 46 * scale
    gap = 130 * scale
    # Broken corner frame, matching the launcher's technical-label style.
    draw.line((x0, y0, x1 - gap, y0), fill=WHITE, width=line)
    draw.line((x0, y0, x0, y1 - gap), fill=WHITE, width=line)
    draw.line((x0 + gap, y1, x1, y1), fill=WHITE, width=line)
    draw.line((x1, y0 + gap, x1, y1), fill=WHITE, width=line)
    return image


def save(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, optimize=True)
    print(f"wrote {path.relative_to(ROOT)}")


FONT_DIRS = [
    Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("/usr/share/fonts/truetype/msttcorefonts"),
    Path("/Library/Fonts"),
]


def load_font(names: list[str], size: int) -> ImageFont.FreeTypeFont:
    for directory in FONT_DIRS:
        for name in names:
            candidate = directory / name
            if candidate.is_file():
                return ImageFont.truetype(str(candidate), size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def spaced_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill,
    spacing: float = 1.0,
    anchor: str = "ls",
) -> None:
    widths = [draw.textlength(character, font=font) for character in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x, y = xy
    if anchor.startswith("r"):
        x -= total
    for character, width in zip(text, widths):
        draw.text((x, y), character, font=font, fill=fill, anchor=anchor)
        x += width + spacing


def patch_hero(mark: Image.Image | None = None) -> None:
    """Replace the old grid mark and EU label in the existing README hero."""
    path = README / "hero.png"
    image = Image.open(path).convert("RGB")
    draw = ImageDraw.Draw(image)

    def clear(x0: int, y0: int, x1: int, y1: int) -> None:
        draw.rectangle((x0, y0, x1, y1), fill=BG)
        for x in range(40, image.width, 40):
            if x0 <= x <= x1:
                draw.line((x, y0, x, y1), fill=GRID)
        for y in range(40, image.height, 40):
            if y0 <= y <= y1:
                draw.line((x0, y, x1, y), fill=GRID)

    clear(96, 124, 332, 368)
    draw.rectangle((104, 141, 310, 339), outline=WHITE, width=2)
    base = render_mark(200) if mark is None else mark
    hero_mark = base.resize((200, 200), Image.LANCZOS)
    image.paste(hero_mark, (107, 140), hero_mark)

    label_font = load_font(["consolab.ttf", "DejaVuSansMono-Bold.ttf"], 32)
    clear(242, 123, 303, 170)
    draw.text((298, 128), "[K]", font=label_font, fill=WHITE, anchor="ra")
    clear(224, 316, 300, 364)
    draw.text((296, 322), "[02]", font=label_font, fill=WHITE, anchor="ra")

    clear(1300, 382, 1592, 450)
    mono = load_font(["consola.ttf", "DejaVuSansMono.ttf"], 14)
    spaced_text(
        draw,
        (1560, 441),
        "ATUMETEKIRBY / TADE / USA",
        mono,
        (111, 111, 111),
        spacing=0.8,
        anchor="rs",
    )
    image.save(path, optimize=True)
    print(f"wrote {path.relative_to(ROOT)}")


def write_window_icon(icon: Image.Image) -> None:
    """Emit the RGBA array included by the runner's window-branding patch."""
    small = icon.resize((64, 64), Image.LANCZOS)
    raw = small.tobytes()
    pixels = [raw[index : index + 4] for index in range(0, len(raw), 4)]
    rows = []
    for index in range(0, len(pixels), 8):
        values = ", ".join(
            f"0x{px[0]:02x}, 0x{px[1]:02x}, 0x{px[2]:02x}, 0x{px[3]:02x}"
            for px in pixels[index : index + 8]
        )
        rows.append(f"    {values},")
    text = (
        "// Generated from assets/KirbyLauncher.ico at 64x64 RGBA.\n"
        "// Included inside frontend.cpp by tools/build_runner.py.\n"
        "#define KMA_WINDOW_ICON_SIZE 64\n"
        "static const unsigned char kKmaWindowIconRGBA"
        "[KMA_WINDOW_ICON_SIZE * KMA_WINDOW_ICON_SIZE * 4] = {\n"
        + "\n".join(rows)
        + "\n};\n"
    )
    path = ROOT / "patches" / "ndsrecomp" / "window_icon.inc"
    path.write_text(text, encoding="ascii")
    print(f"wrote {path.relative_to(ROOT)}")


def main() -> int:
    # One high-resolution render. Everything below is a static resize or frame;
    # the app never calls this module at runtime.
    mark = render_mark()
    save(mark, BRANDING / "kirby-mass-attack-symbol.png")
    for size in (64, 96, 128):
        save(
            mark.resize((size, size), Image.LANCZOS),
            BRANDING / f"kirby-mass-attack-symbol-{size}.png",
        )

    tile = render_tile(mark=mark)
    save(tile, BRANDING / "kirby-mass-attack-tile.png")

    icon = render_icon(512, mark=mark)
    icon.save(
        ROOT / "assets" / "KirbyLauncher.ico",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print("wrote assets/KirbyLauncher.ico")
    write_window_icon(icon)
    patch_hero(mark)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
