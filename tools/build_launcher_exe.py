#!/usr/bin/env python3
"""Package the Kirby launcher as a self-contained folder with PyInstaller.

    python -m pip install -r requirements-launcher.txt
    python tools/build_launcher_exe.py

One program does both sides of RecompLauncher: `--prepare` builds from the
player's ROM and prints `progress ...` lines, `--play` starts the built game,
and no arguments opens the desktop window. It stays a console executable so the
setup step has a stdout; on Windows the bootloader hides the console before
Python starts, so the windowed path never flashes a terminal.

The launcher is built as a folder (exe + `_internal/`) rather than a one-file
exe. One-file builds extract `python312.dll` into `%TEMP%` on every launch,
which antivirus and temp cleaners can delete mid-extraction. A folder has no
extraction step, starts faster, and is installed as-is by every installer.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
IS_WINDOWS = os.name == "nt"
IS_MACOS = sys.platform == "darwin"
LAUNCHER_NAME = "KirbyLauncher.exe" if IS_WINDOWS else "KirbyLauncher"


def release_version(value: str | None) -> str:
    if value:
        return value.strip().lstrip("v") or "0.0.0"
    try:
        tag = subprocess.check_output(
            ["git", "describe", "--tags", "--abbrev=0"],
            cwd=ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return tag.lstrip("v") or "0.0.0"
    except (OSError, subprocess.CalledProcessError):
        return "0.0.0"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version",
        help="release tag embedded in the launcher; defaults to the latest git tag",
    )
    args = parser.parse_args(argv)
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit(
            "PyInstaller is missing. Run:\n"
            "  python -m pip install -r requirements-launcher.txt"
        )

    version = release_version(args.version)
    version_file = ROOT / "work" / "launcher-version.txt"
    version_file.parent.mkdir(parents=True, exist_ok=True)
    version_file.write_text(version + "\n", encoding="utf-8")

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--name",
        "KirbyLauncher",
    ]
    if IS_WINDOWS:
        # A GUI-subsystem exe never opens a terminal, including in Windows
        # Terminal where PyInstaller's --hide-console is ignored. Inherited
        # stdout pipes still work, so --prepare progress reaches RecompLauncher.
        command += [
            "--windowed",
            "--icon",
            str(ROOT / "assets" / "KirbyLauncher.ico"),
        ]
    else:
        command += ["--console"]
        if IS_MACOS and (ROOT / "assets" / "KirbyLauncher.icns").is_file():
            command += ["--icon", str(ROOT / "assets" / "KirbyLauncher.icns")]
    command += [
        "--add-data",
        f"{ROOT / 'assets' / 'branding'}{';' if os.name == 'nt' else ':'}assets/branding",
        "--add-data",
        f"{ROOT / 'patches' / 'ndsrecomp'}{';' if os.name == 'nt' else ':'}patches/ndsrecomp",
        "--add-data",
        f"{ROOT / 'assets' / 'KirbyLauncher.ico'}{';' if os.name == 'nt' else ':'}assets",
        "--add-data",
        f"{version_file}{';' if os.name == 'nt' else ':'}assets",
        "--paths",
        str(TOOLS),
    ]
    command += [
        # The frozen macOS app cannot rely on the host OpenSSL CA paths.
        "--hidden-import", "certifi",
        "--collect-data", "certifi",
    ]
    command.append(str(TOOLS / "launcher_main.py"))
    env = os.environ.copy()
    if IS_MACOS:
        env.setdefault("MACOSX_DEPLOYMENT_TARGET", "12.0")
    subprocess.run(command, cwd=ROOT, check=True, env=env)

    dist = ROOT / "dist"
    launcher_dir = dist / "KirbyLauncher"
    manifest = ROOT / "recomplauncher.json"
    if manifest.is_file():
        shutil.copy2(manifest, launcher_dir / "recomplauncher.json")
    print(f"launcher folder: {launcher_dir}")
    print(f"launcher: {launcher_dir / LAUNCHER_NAME}")
    print(
        "put third_party/ndsrecomp, third_party/recomp-ui, the nested FreeBIOS "
        "images, tools/nds_recompile and toolchain/ next to the launcher "
        "(or use tools/package_release.py)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
