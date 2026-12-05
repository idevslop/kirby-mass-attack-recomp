#!/usr/bin/env python3
"""Package the Kirby launcher as `KirbyLauncher.exe` with PyInstaller.

    python -m pip install -r requirements-launcher.txt
    python tools/build_launcher_exe.py

One program does both sides of RecompLauncher: `--prepare` builds from the
player's ROM and prints `progress ...` lines, `--play` starts the built game,
and no arguments opens the desktop window. It is a console executable so the
setup step has a stdout; the windowed path hides that console itself.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"


def main() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit(
            "PyInstaller is missing. Run:\n"
            "  python -m pip install -r requirements-launcher.txt"
        )

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console",
        "--name",
        "KirbyLauncher",
        "--icon",
        str(ROOT / "assets" / "KirbyLauncher.ico"),
        "--add-data",
        f"{ROOT / 'assets' / 'branding'}{';' if os.name == 'nt' else ':'}assets/branding",
        "--add-data",
        f"{ROOT / 'patches' / 'ndsrecomp'}{';' if os.name == 'nt' else ':'}patches/ndsrecomp",
        "--paths",
        str(TOOLS),
        str(TOOLS / "launcher.py"),
    ]
    subprocess.run(command, cwd=ROOT, check=True)

    dist = ROOT / "dist"
    manifest = ROOT / "recomplauncher.json"
    if manifest.is_file():
        shutil.copy2(manifest, dist / "recomplauncher.json")
    print(f"launcher: {dist / 'KirbyLauncher.exe'}")
    print(
        "put third_party/ndsrecomp, third_party/recomp-ui, the nested FreeBIOS "
        "images, tools/nds_recompile.exe and toolchain/ next to the exe "
        "(or use tools/package_release.py)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
