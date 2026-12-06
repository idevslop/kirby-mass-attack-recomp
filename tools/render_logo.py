#!/usr/bin/env python3
"""Render the minimal ball mark and its app assets.

The mark is an original, generic icon: a solid white ball with two vertical
oval eyes cut out. It is a simple geometric face, not a copy of any character
art or logo.

This is a build-time tool. The shipped launcher only loads the generated PNG and
ICO files, and the runner compiles the generated ``window_icon.inc`` array, so
none of this drawing runs when the app starts.

    python tools/render_logo.py
"""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BRANDING = ROOT / "assets" / "branding"
README = ROOT / "assets" / "readme"
WHITE = (255, 255, 255, 255)
ICON_BG = (11, 11, 11, 255)
BG = (11, 11, 11)
GRID = (25, 25, 25)
CANVAS = 1440
SUPERSAMPLE = 4

# Design proportions in the 1440 canvas.
BALL_RADIUS = 600
EYE_WIDTH = 130
EYE_HEIGHT = 330
EYE_OFFSET = 135
EYE_Y = 560


def render_mark(size: int = CANVAS) -> Image.Image:
    scale = size / CANVAS
    big = size * SUPERSAMPLE
    mask = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(mask)
    cx = cy = 720 * scale * SUPERSAMPLE
    radius = BALL_RADIUS * scale * SUPERSAMPLE
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=255)
    for direction in (-1, 1):
        ex = cx + direction * EYE_OFFSET * scale * SUPERSAMPLE
        ey = EYE_Y * scale * SUPERSAMPLE
        half_width = EYE_WIDTH * scale * SUPERSAMPLE / 2
        half_height = EYE_HEIGHT * scale * SUPERSAMPLE / 2
        draw.ellipse(
            (ex - half_width, ey - half_height, ex + half_width, ey + half_height),
            fill=0,
        )
    mask = mask.resize((size, size), Image.LANCZOS)
    image = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    image.putalpha(mask)
    return image


def rrect(draw: ImageDraw.ImageDraw, box, radius: int, fill) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill)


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
    inner = round(size * 0.90)
    inner_mark = base.resize((inner, inner), Image.LANCZOS)
    image.alpha_composite(inner_mark, ((size - inner) // 2, (size - inner) // 2))
    return image


def render_tile(size: int = 1440, mark: Image.Image | None = None) -> Image.Image:
    """Square store/launcher tile: the ball on transparency."""
    base = render_mark(size) if mark is None else mark
    return base.resize((size, size), Image.LANCZOS)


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
    """Put the ball in the README hero and correct the old EU label."""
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

    clear(80, 100, 380, 390)
    base = render_mark(260) if mark is None else mark
    hero_mark = base.resize((260, 260), Image.LANCZOS)
    image.paste(hero_mark, (92, 110), hero_mark)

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
        + "\n"
        + "static void kma_set_window_icon(SDL_Window* window) {\n"
        + "    if (!window) return;\n"
        + "#if defined(NDS_HAVE_SDL3)\n"
        + "    SDL_Surface* surface = SDL_CreateSurfaceFrom(\n"
        + "        KMA_WINDOW_ICON_SIZE, KMA_WINDOW_ICON_SIZE,\n"
        + "        SDL_PIXELFORMAT_RGBA32,\n"
        + "        const_cast<unsigned char*>(kKmaWindowIconRGBA),\n"
        + "        KMA_WINDOW_ICON_SIZE * 4);\n"
        + "#elif defined(NDS_HAVE_SDL2)\n"
        + "    SDL_Surface* surface = SDL_CreateRGBSurfaceFrom(\n"
        + "        const_cast<unsigned char*>(kKmaWindowIconRGBA),\n"
        + "        KMA_WINDOW_ICON_SIZE, KMA_WINDOW_ICON_SIZE, 32,\n"
        + "        KMA_WINDOW_ICON_SIZE * 4,\n"
        + "        0x000000FFu, 0x0000FF00u, 0x00FF0000u, 0xFF000000u);\n"
        + "#else\n"
        + "    return;\n"
        + "#endif\n"
        + "    if (!surface) return;\n"
        + "    SDL_SetWindowIcon(window, surface);\n"
        + "#if defined(NDS_HAVE_SDL3)\n"
        + "    SDL_DestroySurface(surface);\n"
        + "#else\n"
        + "    SDL_FreeSurface(surface);\n"
        + "#endif\n"
        + "}\n"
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
    save(
        icon.resize((256, 256), Image.LANCZOS),
        BRANDING / "kirby-mass-attack-app-256.png",
    )
    write_window_icon(icon)
    patch_hero(mark)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
