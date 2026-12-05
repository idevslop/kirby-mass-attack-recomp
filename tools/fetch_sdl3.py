#!/usr/bin/env python3
"""Download a pinned SDL3 MinGW development package for the ndsrecomp runner.

The runner needs an SDL3 CMake prefix and SDL3.dll at runtime. This keeps the
download outside the repository (under work/) and prints the prefix to pass to
tools/build_runner.py --sdl3-prefix.

Usage:
    python tools/fetch_sdl3.py
    python tools/fetch_sdl3.py --version 3.4.10 --dest work/toolchains
"""

from __future__ import annotations

import argparse
import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VERSION = "3.4.10"
DEFAULT_DEST = ROOT / "work" / "toolchains"


def download(url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {url}")
    with urllib.request.urlopen(url, timeout=120) as response, target.open("wb") as output:
        shutil.copyfileobj(response, output)


def find_prefix(folder: Path) -> Path | None:
    for dll in folder.rglob("SDL3.dll"):
        if "x86_64-w64-mingw32" in dll.parts:
            return dll.parents[2]
    for dll in folder.rglob("SDL3.dll"):
        return dll.parent
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=DEFAULT_VERSION)
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    dest = args.dest.resolve()
    folder = dest / f"SDL3-devel-{args.version}"
    prefix = find_prefix(folder) if folder.is_dir() else None
    if prefix is not None and not args.force:
        print(f"SDL3 already available: {prefix}")
        return 0

    if folder.exists():
        shutil.rmtree(folder)
    url = (
        "https://github.com/libsdl-org/SDL/releases/download/"
        f"release-{args.version}/SDL3-devel-{args.version}-mingw.zip"
    )
    archive = dest / f"SDL3-devel-{args.version}-mingw.zip"
    download(url, archive)
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zipped:
        zipped.extractall(folder)

    prefix = find_prefix(folder)
    if prefix is None:
        raise SystemExit(f"SDL3.dll was not found under {folder}")
    dll = next(
        (
            path
            for path in prefix.rglob("SDL3.dll")
            if "x86_64-w64-mingw32" in path.parts
        ),
        next(prefix.rglob("SDL3.dll")),
    )
    print(f"SDL3 prefix: {prefix}")
    print(f"SDL3 runtime: {dll}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
