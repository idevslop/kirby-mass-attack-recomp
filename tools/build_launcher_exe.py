#!/usr/bin/env python3
"""Package the Kirby launcher as Windows executables with PyInstaller.

    python -m pip install -r requirements-launcher.txt
    python tools/build_launcher_exe.py

Builds:
    dist/KirbyLauncher.exe   windowed desktop launcher and game start
    dist/KirbyBuilder.exe    console builder used by RecompLauncher prepare

The exes contain the Python launcher and build helpers. The ndsrecomp sources,
the prebuilt recompiler and the compiler toolchain stay beside them, because
the launcher builds the game from the player's ROM at first start.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"


def build(name: str, windowed: bool) -> None:
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        name,
        "--paths",
        str(TOOLS),
        str(TOOLS / "launcher.py"),
    ]
    if windowed:
        command.append("--windowed")
    else:
        command.append("--console")
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit(
            "PyInstaller is missing. Run:\n"
            "  python -m pip install -r requirements-launcher.txt"
        )

    build("KirbyLauncher", windowed=True)
    build("KirbyBuilder", windowed=False)

    dist = ROOT / "dist"
    manifest = ROOT / "recomplauncher.json"
    if manifest.is_file():
        shutil.copy2(manifest, dist / "recomplauncher.json")
    print(f"launcher: {dist / 'KirbyLauncher.exe'}")
    print(f"builder:  {dist / 'KirbyBuilder.exe'}")
    print(
        "put third_party/ndsrecomp, third_party/recomp-ui, third_party/freebios, "
        "tools/nds_recompile.exe and toolchain/ next to the exes "
        "(or use the release packaging step)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
