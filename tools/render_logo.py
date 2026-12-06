#!/usr/bin/env python3
"""Render the Mass Attack Recomp checkered mark and its app assets.

The master mark is an original monochrome checkered block. The launcher header
uses it directly; the icon adds a near-black rounded square so the white cells
stay visible on light taskbars. Nothing here is character art from the game.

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
MASTER = BRANDING / "mass-attack-symbol-source.png"
ICON_BG = (11, 11, 11, 255)
BG = (11, 11, 11)
GRID = (25, 25, 25)


def load_master() -> Image.Image:
    return Image.open(MASTER).convert("RGBA")


def trimmed_master() -> Image.Image:
    """Crop the transparent margin and pad back to a square."""
    image = load_master()
    alpha = image.getchannel("A")
    bbox = alpha.getbbox()
    if bbox:
        image = image.crop(bbox)
    side = max(image.width, image.height)
    margin = max(1, round(side * 0.04))
    canvas = Image.new(
        "RGBA", (side + 2 * margin, side + 2 * margin), (0, 0, 0, 0)
    )
    canvas.alpha_composite(
        image,
        ((canvas.width - image.width) // 2, (canvas.height - image.height) // 2),
    )
    return canvas


def fit(image: Image.Image, width: int, height: int) -> Image.Image:
    """Contain ``image`` inside a box without changing its aspect ratio."""
    scale = min(width / image.width, height / image.height)
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    return image.resize(size, Image.LANCZOS)


def rrect(draw: ImageDraw.ImageDraw, box, radius: int, fill) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill)


def render_icon(size: int = 512) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    margin = round(size * 0.055)
    rrect(
        draw,
        (margin, margin, size - margin, size - margin),
        round(size * 0.22),
        ICON_BG,
    )
    base = trimmed_master()
    inner = fit(base, round(size * 0.86), round(size * 0.86))
    image.alpha_composite(
        inner, ((size - inner.width) // 2, (size - inner.height) // 2)
    )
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
    Path("/System/Library/Fonts"),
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


def hero_fonts() -> tuple[
    ImageFont.FreeTypeFont,
    ImageFont.FreeTypeFont,
    ImageFont.FreeTypeFont,
    ImageFont.FreeTypeFont,
]:
    title = load_font(["arialbd.ttf", "seguisb.ttf", "DejaVuSans-Bold.ttf"], 76)
    subtitle = load_font(["arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"], 36)
    body = load_font(["arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"], 20)
    mono = load_font(["consolab.ttf", "CascadiaMono-Bold.ttf", "DejaVuSansMono-Bold.ttf"], 12)
    return title, subtitle, body, mono


def framed_mark(size: int = 300) -> Image.Image:
    """The hero mark: checkered block inside a thin frame with corner tags."""
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    mono_bold = load_font(
        ["consolab.ttf", "CascadiaMono-Bold.ttf", "DejaVuSansMono-Bold.ttf"],
        max(12, round(size * 0.105)),
    )
    width = max(2, round(size * 0.007))
    margin = round(size * 0.06)
    right = size - margin
    bottom = size - margin
    tag = mono_bold.getbbox("[M]")
    tag_width = tag[2] - tag[0]
    tag_height = tag[3] - tag[1]

    # Frame with gaps at the right for the two tags.
    draw.line((margin, margin, right - tag_width - 8, margin), fill="white", width=width)
    draw.line((margin, bottom, right - tag_width - 8, bottom), fill="white", width=width)
    draw.line((margin, margin, margin, bottom), fill="white", width=width)
    draw.line((right, margin + tag_height + 6, right, bottom - tag_height - 6), fill="white", width=width)

    base = trimmed_master()
    inner = fit(base, right - margin - 2 * width, bottom - margin - 2 * width)
    image.alpha_composite(
        inner, ((size - inner.width) // 2, (size - inner.height) // 2)
    )

    draw.text((right, margin - 2), "[M]", font=mono_bold, fill="white", anchor="ra")
    draw.text((right, bottom + 2), "[02]", font=mono_bold, fill="white", anchor="rd")
    return image


def render_hero() -> Image.Image:
    """1600x480 README banner: framed mark, wordmark, platform strip."""
    width, height = 1600, 480
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    for x in range(0, width, 40):
        draw.line((x, 0, x, height), fill=GRID)
    for y in range(0, height, 40):
        draw.line((0, y, width, y), fill=GRID)

    title, subtitle, body, mono = hero_fonts()
    mark = framed_mark(300)
    image.paste(mark, (86, 90), mark)

    draw.text((440, 178), "MASS ATTACK", font=title, fill=(255, 255, 255))
    draw.text((444, 258), "RECOMP", font=subtitle, fill=(168, 168, 168))
    draw.text(
        (444, 318),
        "Nintendo DS / native static recompilation",
        font=body,
        fill=(242, 242, 242),
    )
    draw.line((440, 388, 1120, 388), fill=(36, 36, 36))
    draw.text(
        (440, 428),
        "WINDOWS / LINUX / MACOS   /   SDL3 / 60 FPS",
        font=mono,
        fill=(168, 168, 168),
    )

    draw.text((1560, 44), "IDEVSLOP / OS", font=mono, fill=(111, 111, 111), anchor="ra")
    draw.text(
        (1560, 66),
        "NATIVE / MULTIPLATFORM",
        font=mono,
        fill=(74, 74, 74),
        anchor="ra",
    )
    draw.text(
        (1560, 428),
        "NATIVE / TADE / USA",
        font=mono,
        fill=(111, 111, 111),
        anchor="ra",
    )
    return image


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
        "// Generated from assets/MassAttackLauncher.ico at 64x64 RGBA.\n"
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
    master = trimmed_master()
    for size in (64, 96, 128, 256, 1440):
        if size == 1440:
            save(master, BRANDING / "mass-attack-symbol.png")
            save(master, BRANDING / "mass-attack-tile.png")
        else:
            save(
                fit(master, size, size),
                BRANDING / f"mass-attack-symbol-{size}.png",
            )

    icon = render_icon(512)
    icon.save(
        ROOT / "assets" / "MassAttackLauncher.ico",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print("wrote assets/MassAttackLauncher.ico")
    try:
        icon.save(ROOT / "assets" / "MassAttackLauncher.icns", format="ICNS")
        print("wrote assets/MassAttackLauncher.icns")
    except Exception as error:  # Pillow without ICNS support
        print(f"skipped ICNS: {error}")
    save(icon.resize((256, 256), Image.LANCZOS), BRANDING / "mass-attack-app-256.png")
    save(render_hero(), README / "hero.png")
    write_window_icon(icon)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
