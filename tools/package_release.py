#!/usr/bin/env python3
"""Assemble a portable Kirby Mass Attack Recomp folder from this checkout.

    python tools/build_launcher_exe.py
    python tools/package_release.py --toolchain "D:/llvm-mingw/bin" --sdl3-prefix "work/toolchains/SDL3-devel-3.4.10/SDL3-3.4.10" --zip

The release contains the two launchers, recomplauncher.json, the ndsrecomp
sources, the FreeBIOS images and the prebuilt recompiler. The compiler
toolchain and SDL3 are copied when their paths are given; without them the
launcher expects them under toolchain/ next to itself.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def copy_tree(source: Path, destination: Path) -> None:
    if not source.is_dir():
        return
    ignore = shutil.ignore_patterns(
        ".git", "build", "out", "work", "__pycache__", "*.pyc", "*.pdb"
    )
    shutil.copytree(source, destination, ignore=ignore, dirs_exist_ok=True)


def find_recompiler(explicit: Path | None) -> Path | None:
    candidates = []
    if explicit:
        candidates.append(explicit)
    candidates += [
        ROOT / "work" / "ndsrecomp" / "build" / "Release" / "nds_recompile.exe",
        ROOT / "work" / "ndsrecomp" / "build" / "nds_recompile.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


def find_cmake() -> Path | None:
    found = shutil.which("cmake")
    return Path(found).resolve().parent.parent if found else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=DIST / "KirbyRecomp-Windows-x64",
    )
    parser.add_argument("--toolchain", type=Path, help="LLVM-MinGW bin directory")
    parser.add_argument("--sdl3-prefix", type=Path, help="SDL3 CMake prefix")
    parser.add_argument("--cmake-root", type=Path, help="CMake install root")
    parser.add_argument("--ninja", type=Path, help="ninja.exe")
    parser.add_argument("--recompiler", type=Path)
    parser.add_argument("--zip", action="store_true")
    args = parser.parse_args(argv)

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    launcher = DIST / "KirbyLauncher.exe"
    if not launcher.is_file():
        raise SystemExit(
            "missing dist/KirbyLauncher.exe; "
            "run tools/build_launcher_exe.py first"
        )
    shutil.copy2(launcher, out / launcher.name)
    shutil.copy2(ROOT / "recomplauncher.json", out / "recomplauncher.json")
    for name in ("README.md", "LICENSE"):
        if (ROOT / name).is_file():
            shutil.copy2(ROOT / name, out / name)

    copy_tree(ROOT / "third_party" / "ndsrecomp", out / "third_party" / "ndsrecomp")
    copy_tree(ROOT / "third_party" / "recomp-ui", out / "third_party" / "recomp-ui")
    copy_tree(
        ROOT / "third_party" / "RecompAchievements",
        out / "third_party" / "RecompAchievements",
    )
    copy_tree(ROOT / "patches", out / "patches")
    copy_tree(ROOT / "achievements", out / "achievements")

    recompiler = find_recompiler(args.recompiler)
    if recompiler:
        tools_dir = out / "tools"
        tools_dir.mkdir(exist_ok=True)
        shutil.copy2(recompiler, tools_dir / "nds_recompile.exe")
        print(f"recompiler: {recompiler}")
    else:
        print("warning: nds_recompile.exe not found; build it first")

    if args.toolchain:
        # A LLVM-MinGW install has bin/, lib/ and include/; the launcher looks
        # for toolchain/llvm-mingw/bin next to itself.
        source = args.toolchain.resolve()
        root = source.parent if source.name.lower() == "bin" else source
        copy_tree(root, out / "toolchain" / "llvm-mingw")
        print(f"toolchain: {root}")
    if args.sdl3_prefix:
        source = args.sdl3_prefix.resolve()
        copy_tree(source, out / "toolchain" / "SDL3")
        print(f"SDL3: {source}")

    cmake_root = args.cmake_root.resolve() if args.cmake_root else find_cmake()
    if cmake_root and (cmake_root / "bin").is_dir():
        copy_tree(cmake_root, out / "toolchain" / "cmake")
        print(f"CMake: {cmake_root}")
    ninja = args.ninja
    if ninja is None:
        found = shutil.which("ninja")
        ninja = Path(found) if found else None
    if ninja and ninja.is_file():
        bin_dir = out / "toolchain" / "bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ninja, bin_dir / "ninja.exe")
        print(f"Ninja: {ninja}")

    if not (out / "toolchain" / "llvm-mingw" / "bin").is_dir():
        (out / "toolchain").mkdir(exist_ok=True)
        (out / "toolchain" / "README.txt").write_text(
            "Put your LLVM-MinGW install here as toolchain/llvm-mingw "
            "(with bin/clang++.exe) and the SDL3 development package as "
            "toolchain/SDL3. The launcher builds the game from your ROM at "
            "first start.\n",
            encoding="utf-8",
        )

    print(f"release: {out}")
    if args.zip:
        archive = shutil.make_archive(str(out), "zip", root_dir=out)
        print(f"zip: {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
