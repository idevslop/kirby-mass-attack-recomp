#!/usr/bin/env python3
"""Render the README's custom charts.

Run this after editing progress.json. The script only writes the SVGs; there
is no CI job that commits them. Copyable hashes and commands stay in README
text, never inside the charts.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "assets" / "readme"
FONT_MONO = "Cascadia Mono, SFMono-Regular, Consolas, monospace"
FONT_SANS = "Segoe UI, Inter, -apple-system, Helvetica Neue, Arial, sans-serif"


def shell(width: int, height: int, extra_defs: str = "") -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        "<defs>",
        '<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">',
        '<path d="M40 0H0V40" fill="none" stroke="#191919"/>',
        "</pattern>",
        '<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">',
        '<path d="M0 0L10 5L0 10z" fill="#6f6f6f"/>',
        "</marker>",
        extra_defs,
        "</defs>",
        f'<rect width="{width}" height="{height}" fill="#0b0b0b"/>',
        f'<rect width="{width}" height="{height}" fill="url(#grid)"/>',
    ]


def text(
    x: int,
    y: int,
    value: str,
    *,
    size: int = 11,
    fill: str = "#d0d0d0",
    anchor: str | None = None,
    spacing: int | None = None,
    font: str = FONT_MONO,
) -> str:
    attributes = [
        f'x="{x}"',
        f'y="{y}"',
        f'fill="{fill}"',
        f'font-family="{font}"',
        f'font-size="{size}"',
    ]
    if anchor:
        attributes.append(f'text-anchor="{anchor}"')
    if spacing is not None:
        attributes.append(f'letter-spacing="{spacing}"')
    return f'<text {" ".join(attributes)}>{escape(value)}</text>'


def progress_svg(data: dict) -> str:
    milestones = data.get("milestones", [])
    height = 168 + len(milestones) * 34
    overall = round(sum(float(item.get("percent", 0)) for item in milestones) / max(1, len(milestones)))
    lines = shell(1200, height)
    lines += [
        text(32, 48, "PORT PROGRESS", size=20, fill="#f2f2f2", spacing=4),
        text(32, 70, "STATIC CHART / COPYABLE HASHES AND COMMANDS ARE IN README TEXT", size=10, fill="#6f6f6f", spacing=2),
        text(1168, 48, f"{overall}%", size=44, fill="#f2f2f2", anchor="end"),
        text(1168, 68, "OVERALL", size=9, fill="#6f6f6f", anchor="end", spacing=2),
        '<rect x="32" y="88" width="1136" height="1" fill="#242424"/>',
        text(32, 108, "MILESTONE", size=8, fill="#6f6f6f", spacing=2),
        text(300, 108, "PROGRESS", size=8, fill="#6f6f6f", spacing=2),
        text(1000, 108, "%", size=8, fill="#6f6f6f", anchor="end", spacing=2),
        text(1040, 108, "STATE", size=8, fill="#6f6f6f", spacing=2),
    ]

    for index, item in enumerate(milestones):
        row = 128 + index * 34
        percent = max(0.0, min(100.0, float(item.get("percent", 0))))
        state = str(item.get("state", "planned")).lower()
        label = escape(str(item.get("label", item.get("id", "?")).upper()))
        fill = "#f2f2f2" if state == "done" else "#d8d8d8" if state == "active" else "#3a3a3a"
        fill_width = 670.0 * percent / 100.0
        lines += [
            text(32, row + 4, f"{index + 1:02d} / {label}", size=10, spacing=1),
            f'<rect x="300" y="{row - 8}" width="670" height="12" fill="#141414" stroke="#222222"/>',
            f'<rect x="300" y="{row - 8}" width="{fill_width:.2f}" height="12" fill="{fill}"/>',
            f'<path d="M467 {row - 8}V{row + 4}M635 {row - 8}V{row + 4}M802 {row - 8}V{row + 4}" stroke="#2a2a2a" stroke-width="1"/>',
            text(1000, row + 4, f"{percent:g}%", size=9, anchor="end"),
            text(1040, row + 4, state.upper(), size=8, fill="#6f6f6f", spacing=1),
        ]

    footer_y = height - 24
    lines += [
        f'<rect x="32" y="{height - 52}" width="1136" height="1" fill="#242424"/>',
        text(
            32,
            footer_y,
            f"STATUS / {data.get('status', 'IN PROGRESS')} / UPDATED {data.get('updated', '')}",
            size=9,
            fill="#6f6f6f",
            spacing=1,
        ),
        text(1168, footer_y, "IDEVSLOP / OS", size=9, fill="#3f3f3f", anchor="end", spacing=1),
        "</svg>",
    ]
    return "\n".join(lines)


def box(x: int, y: int, width: int, height: int, title: str, subtitle: list[str]) -> list[str]:
    lines = [
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="#111111" stroke="#2d2d2d"/>',
        text(x + 14, y + 24, title, size=12, fill="#f2f2f2", spacing=1),
    ]
    for index, line in enumerate(subtitle):
        lines.append(text(x + 14, y + 44 + index * 15, line, size=9, fill="#8f8f8f"))
    return lines


def pipeline_svg() -> str:
    lines = shell(1200, 380)
    lines += [
        text(32, 48, "NATIVE PIPELINE", size=20, fill="#f2f2f2", spacing=4),
        text(32, 70, "STATIC RECOMPILATION / SDL3 HOST / NO RUNTIME EMULATOR", size=10, fill="#6f6f6f", spacing=2),
        '<rect x="32" y="88" width="1136" height="1" fill="#242424"/>',
    ]

    lines += box(40, 106, 212, 64, "KIRBY MASS ATTACK", ["USA / Europe dumps", "hashes are in README text"])
    lines += box(40, 188, 212, 64, "BIOS", ["ARM9 + ARM7 dumps", "SHA-1 checked locally"])
    lines += box(40, 270, 212, 64, "FIRMWARE", ["retail image or generated", "boot path selection"])

    lines += box(330, 152, 202, 96, "NDS_RECOMPILE", ["ARM9 + ARM7 configs", "overlay banks optional", "boot-trace seeds"])
    lines += box(584, 152, 184, 96, "GENERATED BANKS", ["C bodies + dispatch", "kept under work/", "never committed"])
    lines += box(820, 152, 168, 96, "NDS_RUNNER", ["dual-CPU runtime", "ndsrecomp v0.6.11"])
    lines += box(1030, 164, 138, 72, "SDL3", ["D3D + WASAPI", "interactive"])

    for y in (138, 220, 302):
        lines.append(f'<path d="M252 {y}H330" stroke="#6f6f6f" stroke-width="1" marker-end="url(#arrow)"/>')
    for x1, x2, y in ((532, 584, 200), (768, 820, 200), (988, 1030, 200)):
        lines.append(f'<path d="M{x1} {y}H{x2}" stroke="#6f6f6f" stroke-width="1" marker-end="url(#arrow)"/>')

    lines += box(330, 276, 202, 54, "BOOT TRACE + TOOLS", ["static seeds / input checks", "text output, no game data"])
    lines.append('<path d="M431 276V248" stroke="#6f6f6f" stroke-width="1" marker-end="url(#arrow)"/>')

    lines += [
        '<rect x="32" y="344" width="1136" height="1" fill="#242424"/>',
        text(32, 362, "ILLUSTRATIVE CHART / COPYABLE HASHES AND COMMANDS ARE IN THE README", size=9, fill="#6f6f6f", spacing=1),
        text(1168, 362, "IDEVSLOP / OS", size=9, fill="#3f3f3f", anchor="end", spacing=1),
        "</svg>",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--progress", type=Path, default=ROOT / "progress.json")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    data = json.loads(args.progress.read_text(encoding="utf-8-sig"))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "progress.svg").write_text(progress_svg(data), encoding="utf-8")
    (args.out / "pipeline.svg").write_text(pipeline_svg(), encoding="utf-8")
    print(f"wrote {args.out / 'progress.svg'} and {args.out / 'pipeline.svg'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
