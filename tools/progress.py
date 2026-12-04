#!/usr/bin/env python3
"""Generate the README progress and activity charts from local data.

The milestone percentages are edited by hand in progress.json. The chart
itself, the commit count, the line count and the weekly activity are derived
from the repository on every run. The GitHub workflow runs this on each push.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import date, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "readme"
CODE_EXTS = {
    ".c",
    ".h",
    ".cc",
    ".cpp",
    ".cxx",
    ".hpp",
    ".py",
    ".rs",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".cmake",
    ".toml",
    ".yml",
    ".yaml",
    ".md",
}
SKIP_DIRS = {".git", "assets", "build", "out", "generated", "work", "roms", "dump", "extracted"}


def git(*args: str) -> str:
    try:
        return subprocess.check_output(
            ["git", *args],
            cwd=ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return ""


def load_progress() -> dict:
    return json.loads((ROOT / "progress.json").read_text(encoding="utf-8"))


def commit_rows() -> list[tuple[str, str]]:
    output = git("log", "--format=%H%x09%ad", "--date=short")
    rows: list[tuple[str, str]] = []
    for line in output.splitlines():
        if "\t" not in line:
            continue
        sha, day = line.split("\t", 1)
        rows.append((sha, day))
    return rows


def repo_parts(path: Path) -> tuple[str, ...]:
    """Path parts relative to the repository root.

    Absolute paths on CI include directories such as /home/runner/work, so
    skip checks must only ever look at the portion inside the repository.
    """
    try:
        return path.relative_to(ROOT).parts
    except ValueError:
        return path.parts


def count_lines() -> int:
    total = 0
    for base in ("src", "runtime", "tools", "docs"):
        folder = ROOT / base
        if not folder.exists():
            continue
        for path in folder.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in CODE_EXTS:
                continue
            if any(part in SKIP_DIRS for part in repo_parts(path)):
                continue
            try:
                total += sum(1 for line in path.read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip())
            except OSError:
                pass
    return total


def count_tests() -> int:
    total = 0
    tests_dir = ROOT / "tests"
    if not tests_dir.exists():
        return 0
    for path in tests_dir.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in repo_parts(path)):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if path.suffix == ".py":
            total += len(re.findall(r"^\s*def test_", text, re.MULTILINE))
        elif path.suffix in (".cpp", ".cc", ".cxx"):
            total += len(
                re.findall(r"^void run_\w+_tests\(\)\s*\{", text, re.MULTILINE)
            )
    return total


def week_buckets(rows: list[tuple[str, str]], weeks: int = 12) -> list[tuple[date, int]]:
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    starts = [monday - timedelta(weeks=weeks - 1 - index) for index in range(weeks)]
    counts = {start: 0 for start in starts}
    for _sha, day in rows:
        try:
            parsed = date.fromisoformat(day)
        except ValueError:
            continue
        for start in starts:
            if start <= parsed < start + timedelta(days=7):
                counts[start] += 1
                break
    return [(start, counts[start]) for start in starts]


def svg_shell(width: int, height: int, extra_defs: str = "") -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        "<defs>",
        '<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">',
        '<path d="M40 0H0V40" fill="none" stroke="#191919"/>',
        "</pattern>",
        extra_defs,
        "</defs>",
        f'<rect width="{width}" height="{height}" fill="#0b0b0b"/>',
        f'<rect width="{width}" height="{height}" fill="url(#grid)"/>',
    ]


def progress_svg(data: dict, stats: dict) -> str:
    milestones = data.get("milestones", [])
    height = 168 + len(milestones) * 34
    overall = round(sum(float(item.get("percent", 0)) for item in milestones) / max(1, len(milestones)))
    lines = svg_shell(1200, height)
    lines += [
        '<text x="32" y="48" fill="#f2f2f2" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="20" letter-spacing="4">PORT PROGRESS</text>',
        '<text x="32" y="70" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="10" letter-spacing="2">AUTO-GENERATED FROM progress.json / PUSH TO REFRESH</text>',
        f'<text x="1168" y="48" fill="#f2f2f2" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="44" text-anchor="end">{overall}%</text>',
        '<text x="1168" y="68" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="9" text-anchor="end" letter-spacing="2">OVERALL</text>',
        '<rect x="32" y="88" width="1136" height="1" fill="#242424"/>',
        '<text x="32" y="108" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="8" letter-spacing="2">MILESTONE</text>',
        '<text x="300" y="108" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="8" letter-spacing="2">PROGRESS</text>',
        '<text x="1030" y="108" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="8" text-anchor="end" letter-spacing="2">%</text>',
        '<text x="1070" y="108" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="8" letter-spacing="2">STATE</text>',
    ]

    for index, item in enumerate(milestones):
        row = 128 + index * 34
        percent = max(0.0, min(100.0, float(item.get("percent", 0))))
        state = str(item.get("state", "planned")).lower()
        label = escape(str(item.get("label", item.get("id", "?"))).upper())
        fill = "#f2f2f2" if state == "done" else "#d8d8d8" if state == "active" else "#3a3a3a"
        fill_width = 700.0 * percent / 100.0
        lines += [
            f'<text x="32" y="{row + 4}" fill="#d0d0d0" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="10" letter-spacing="1">{index + 1:02d} / {label}</text>',
            f'<rect x="300" y="{row - 8}" width="700" height="12" fill="#141414" stroke="#222222"/>',
            f'<rect x="300" y="{row - 8}" width="{fill_width:.2f}" height="12" fill="{fill}"/>',
            f'<path d="M475 {row - 8}V{row + 4}M650 {row - 8}V{row + 4}M825 {row - 8}V{row + 4}" stroke="#2a2a2a" stroke-width="1"/>',
            f'<text x="1030" y="{row + 4}" fill="#d0d0d0" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="9" text-anchor="end">{percent:g}%</text>',
            f'<text x="1070" y="{row + 4}" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="8" letter-spacing="1">{state.upper()}</text>',
        ]

    footer_y = height - 24
    tests = int(stats["tests"])
    test_label = f"{tests} TEST" if tests == 1 else f"{tests} TESTS"
    lines += [
        f'<rect x="32" y="{height - 52}" width="1136" height="1" fill="#242424"/>',
        f'<text x="32" y="{footer_y}" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="9" letter-spacing="1">{stats["commits"]} COMMITS / {stats["loc"]} LINES / {test_label} / LAST {stats["last"]} / {stats["date"]}</text>',
        f'<text x="1168" y="{footer_y}" fill="#3f3f3f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="9" text-anchor="end" letter-spacing="1">IDEVSLOP / OS</text>',
        "</svg>",
    ]
    return "\n".join(lines)


def activity_svg(weeks: list[tuple[date, int]], stats: dict) -> str:
    width, height = 1200, 280
    baseline, top = 196, 108
    max_count = max((count for _start, count in weeks), default=0) or 1
    lines = svg_shell(width, height)
    lines += [
        '<text x="32" y="48" fill="#f2f2f2" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="20" letter-spacing="4">COMMIT ACTIVITY</text>',
        '<text x="32" y="70" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="10" letter-spacing="2">LAST 12 WEEKS / AUTO-GENERATED FROM GIT HISTORY</text>',
        f'<text x="1168" y="48" fill="#d0d0d0" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="28" text-anchor="end">{stats["commits"]}</text>',
        '<text x="1168" y="66" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="9" text-anchor="end" letter-spacing="2">TOTAL COMMITS</text>',
        f'<path d="M32 {baseline}H1168M32 {top}H1168M32 {(baseline + top) / 2:.1f}H1168" stroke="#222222" stroke-width="1"/>',
    ]
    step = 1100 / len(weeks)
    bar_width = 52
    for index, (start, count) in enumerate(weeks):
        x = 44 + index * step
        bar_height = 2 if count == 0 else max(4, (baseline - top) * count / max_count)
        y = baseline - bar_height
        colour = "#f2f2f2" if count else "#2a2a2a"
        lines += [
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width}" height="{bar_height:.1f}" fill="{colour}"/>',
            f'<text x="{x + bar_width / 2:.1f}" y="{y - 6:.1f}" fill="#d0d0d0" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="9" text-anchor="middle">{count}</text>',
            f'<text x="{x + bar_width / 2:.1f}" y="{baseline + 18}" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="8" text-anchor="middle">{start.strftime("%m-%d")}</text>',
        ]
    lines += [
        f'<text x="32" y="{height - 20}" fill="#6f6f6f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="9" letter-spacing="1">LAST COMMIT {stats["last"]} / {stats["date"]}</text>',
        f'<text x="1168" y="{height - 20}" fill="#3f3f3f" font-family="Cascadia Mono, SFMono-Regular, Consolas, monospace" font-size="9" text-anchor="end" letter-spacing="1">IDEVSLOP / OS</text>',
        "</svg>",
    ]
    return "\n".join(lines)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    data = load_progress()
    rows = commit_rows()
    weeks = week_buckets(rows)
    last = rows[0][0][:7] if rows else "none"
    last_date = rows[0][1] if rows else "—"
    stats = {
        "commits": len(rows),
        "loc": count_lines(),
        "tests": count_tests(),
        "last": last,
        "date": last_date,
    }
    (OUT / "progress.svg").write_text(progress_svg(data, stats), encoding="utf-8")
    (OUT / "activity.svg").write_text(activity_svg(weeks, stats), encoding="utf-8")
    print(
        f"wrote progress.svg and activity.svg "
        f"({stats['commits']} commits, {stats['loc']} lines, {stats['tests']} tests)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
