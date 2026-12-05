#!/usr/bin/env python3
"""Launch the generated Kirby runner with SDL3 presentation.

Run tools/build_ndsrecomp.py and tools/build_runner.py first. The ROM path is
read from the generated manifest, so no game data is stored in this script.

Usage:
    python tools/play.py
    python tools/play.py --freebios
    python tools/play.py --rom "Kirby Mass Attack (USA).nds"
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORK = ROOT / "work" / "ndsrecomp"
DEFAULT_SDL = (
    ROOT / "work" / "toolchains" / "SDL3-devel-3.4.10" / "SDL3-3.4.10"
)


def find_toolchain(explicit: Path | None) -> Path | None:
    if explicit:
        return explicit
    on_path = shutil.which("clang++.exe") or shutil.which("clang++")
    if on_path:
        return Path(on_path).parent
    return None


def find_sdl_bin(prefix: Path | None) -> Path | None:
    if prefix:
        candidates = list(prefix.rglob("SDL3.dll"))
        for dll in candidates:
            if "x86_64-w64-mingw32" in dll.parts:
                return dll.parent
        if candidates:
            return candidates[0].parent
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--rom", type=Path)
    parser.add_argument("--bios", type=Path, default=ROOT / "bios")
    parser.add_argument(
        "--firmware",
        type=Path,
        default=ROOT / "bios" / "firmware-MACg.bin",
        help="firmware image for the firmware boot path",
    )
    parser.add_argument(
        "--freebios",
        action="store_true",
        help="use FreeBIOS + generated firmware and direct boot",
    )
    parser.add_argument("--toolchain", type=Path, help="LLVM-MinGW bin directory")
    parser.add_argument("--sdl3-prefix", type=Path, default=DEFAULT_SDL)
    parser.add_argument("--no-save", action="store_true", help="do not persist a save file")
    parser.add_argument("--save", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--dry-run", action="store_true", help="print the command only")
    args = parser.parse_args(argv)

    work = args.work.resolve()
    manifest_path = work / "manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(f"{manifest_path} is missing; run tools/build_ndsrecomp.py")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    runner = work / "runner" / "nds_runner.exe"
    if not runner.is_file():
        raise SystemExit(f"{runner} is missing; run tools/build_runner.py")
    rom = args.rom.resolve() if args.rom else Path(manifest["rom"].get("path", ""))
    if not rom.is_file():
        raise SystemExit(f"ROM not found: {rom} (pass --rom)")
    bios = args.bios.resolve()
    for name in ("biosnds9.rom", "biosnds7.rom"):
        if not (bios / name).is_file():
            raise SystemExit(f"missing BIOS: {bios / name}")

    command = [
        str(runner),
        str(bios),
        "1000000000",
        "--rom",
        str(rom),
        "--config",
        str(work / "game.toml"),
        "--interactive",
    ]
    if args.freebios:
        command += ["--freebios", "--generated-firmware", "--boot", "direct"]
    else:
        firmware = args.firmware.resolve()
        if not firmware.is_file():
            raise SystemExit(
                f"missing firmware: {firmware} (or pass --freebios)"
            )
        command += ["--boot", "firmware", "--firmware-path", str(firmware)]

    if not args.no_save:
        state = work / "state"
        state.mkdir(parents=True, exist_ok=True)
        command += ["--save-path", str(state / "kirby.sav")]
    else:
        command.append("--no-save")

    env = os.environ.copy()
    toolchain = find_toolchain(args.toolchain)
    sdl_bin = find_sdl_bin(args.sdl3_prefix)
    paths = [str(path) for path in (sdl_bin, toolchain) if path]
    if paths:
        env["PATH"] = os.pathsep.join(paths + [env.get("PATH", "")])

    print("launching", runner)
    print("ROM:", rom)
    print("controls: arrows, Z=A, X=B, S=X, A=Y, Q=L, W=R, Enter=Start")
    print("bottom-screen mouse = touch, Esc = settings")
    if args.dry_run:
        print("command:", " ".join(f'"{part}"' if " " in part else part for part in command))
        return 0
    return subprocess.run(command, cwd=work, env=env).returncode


if __name__ == "__main__":
    raise SystemExit(main())
