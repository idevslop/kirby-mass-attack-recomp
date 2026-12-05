#!/usr/bin/env python3
"""Fetch or build a pinned SDL3 development package for the runner.

Windows uses the official MinGW zip. Linux and macOS build the same SDL3
release from source into ``work/toolchains/SDL3-<version>``, because the SDL
project does not publish Linux or macOS development archives.

Usage:
    python tools/fetch_sdl3.py
    python tools/fetch_sdl3.py --version 3.4.10 --dest work/toolchains
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VERSION = "3.4.10"
DEFAULT_DEST = ROOT / "work" / "toolchains"
IS_WINDOWS = os.name == "nt"
IS_MACOS = sys.platform == "darwin"


def download(url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {url}")
    with urllib.request.urlopen(url, timeout=120) as response, target.open("wb") as output:
        shutil.copyfileobj(response, output)


def find_prefix(folder: Path) -> Path | None:
    if not folder.is_dir():
        return None
    if any(folder.rglob("SDL3Config.cmake")):
        return folder
    if IS_WINDOWS:
        for dll in folder.rglob("SDL3.dll"):
            if "x86_64-w64-mingw32" in dll.parts:
                return dll.parents[2]
        for dll in folder.rglob("SDL3.dll"):
            return dll.parent
    else:
        pattern = "libSDL3*.dylib" if IS_MACOS else "libSDL3.so*"
        if any(folder.rglob(pattern)):
            return folder
    return None


def build_from_source(version: str, dest: Path) -> Path:
    prefix = dest / f"SDL3-{version}"
    source = dest / f"SDL3-src-{version}"
    archive = dest / f"SDL3-{version}.tar.gz"
    if not source.is_dir():
        download(
            "https://github.com/libsdl-org/SDL/releases/download/"
            f"release-{version}/SDL3-{version}.tar.gz",
            archive,
        )
        extract_dir = dest / f"SDL3-extract-{version}"
        shutil.rmtree(extract_dir, ignore_errors=True)
        extract_dir.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive, "r:gz") as tar:
            tar.extractall(extract_dir)
        extracted = extract_dir / f"SDL3-{version}"
        if not extracted.is_dir():
            raise SystemExit(f"SDL3 source tree was not found under {extract_dir}")
        shutil.move(str(extracted), source)
        shutil.rmtree(extract_dir, ignore_errors=True)
    build = dest / f"SDL3-build-{version}"
    shutil.rmtree(build, ignore_errors=True)
    configure = [
        "cmake",
        "-S",
        str(source),
        "-B",
        str(build),
        "-G",
        "Ninja",
        "-DCMAKE_BUILD_TYPE=Release",
        f"-DCMAKE_INSTALL_PREFIX={prefix}",
        "-DSDL_SHARED=ON",
        "-DSDL_STATIC=OFF",
        "-DSDL_TESTS=OFF",
        "-DSDL_EXAMPLES=OFF",
        "-DSDL_INSTALL_TESTS=OFF",
    ]
    if IS_MACOS:
        configure.append("-DCMAKE_OSX_DEPLOYMENT_TARGET=12.0")
    subprocess.run(configure, check=True)
    subprocess.run(
        ["cmake", "--build", str(build), "--parallel", str(os.cpu_count() or 2)],
        check=True,
    )
    subprocess.run(["cmake", "--install", str(build)], check=True)
    return prefix


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=DEFAULT_VERSION)
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    dest = args.dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)

    if not IS_WINDOWS:
        prefix = dest / f"SDL3-{args.version}"
        if find_prefix(prefix) is not None and not args.force:
            print(f"SDL3 already available: {prefix}")
            return 0
        prefix = build_from_source(args.version, dest)
        print(f"SDL3 prefix: {prefix}")
        return 0

    folder = dest / f"SDL3-devel-{args.version}"
    prefix = find_prefix(folder)
    if prefix is not None and not args.force:
        print(f"SDL3 already available: {prefix}")
        return 0

    if folder.exists():
        shutil.rmtree(folder)
    archive = dest / f"SDL3-devel-{args.version}-mingw.zip"
    download(
        "https://github.com/libsdl-org/SDL/releases/download/"
        f"release-{args.version}/SDL3-devel-{args.version}-mingw.zip",
        archive,
    )
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zipped:
        zipped.extractall(folder)

    prefix = find_prefix(folder)
    if prefix is None:
        raise SystemExit(f"SDL3 runtime was not found under {folder}")
    print(f"SDL3 prefix: {prefix}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
