#!/usr/bin/env python3
"""Stage the bundled live-overlay compiler toolchain.

The runner can compile Tier-3 pages (runtime-written ITCM/overlay code) into
cached native DLLs with TinyCC. That path needs a small, self-contained
toolchain beside `nds_runner.exe`:

    overlay_toolchain/
      python/               portable Python (PSF license)
      tcc/                  TinyCC 0.9.27 (LGPL-2.1)
      nds_recompile.exe      the project recompiler
      include/              runtime_arm.h + runtime_arm_types.h
      compile_live_shards.py
      LICENSES/

No game code is stored here. The player's own ROM bytes are passed to the
compiler at runtime; the resulting DLLs live in the player's work folder.

Usage:
    python tools/build_overlay_toolchain.py
    python tools/build_overlay_toolchain.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
IS_WINDOWS = os.name == "nt"

PYTHON_VERSION = "3.12.10"
PYTHON_URL = (
    f"https://www.python.org/ftp/python/{PYTHON_VERSION}/"
    f"python-{PYTHON_VERSION}-embed-amd64.zip"
)
TCC_VERSION = "0.9.27"
TCC_URL = (
    "https://download.savannah.gnu.org/releases/tinycc/"
    "tcc-0.9.27-win64-bin.zip"
)
LGPL_URL = "https://www.gnu.org/licenses/old-licenses/lgpl-2.1.txt"

DEFAULT_RECOMPILER = ROOT / "work" / "ndsrecomp" / "build" / "Release" / "nds_recompile.exe"
DEFAULT_OUT = ROOT / "work" / "overlay-toolchain"
DEFAULT_CACHE = ROOT / "work" / "overlay-toolchain-downloads"


def download(url: str, target: Path) -> Path:
    if target.is_file() and target.stat().st_size > 0:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {url}")
    with urllib.request.urlopen(url, timeout=120) as response:
        data = response.read()
    target.write_bytes(data)
    return target


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_zip(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(destination)


def copy_python(downloads: Path, out: Path) -> None:
    archive = download(PYTHON_URL, downloads / f"python-{PYTHON_VERSION}-embed-amd64.zip")
    staging = out / "python"
    if (staging / "python.exe").is_file():
        return
    staging.mkdir(parents=True, exist_ok=True)
    extract_zip(archive, staging)


def copy_tcc(downloads: Path, out: Path) -> None:
    archive = download(TCC_URL, downloads / f"tcc-{TCC_VERSION}-win64-bin.zip")
    staging = out / ".tcc-extract"
    if (out / "tcc" / "tcc.exe").is_file():
        return
    extract_zip(archive, staging)
    source = staging / "tcc"
    if not (source / "tcc.exe").is_file():
        raise SystemExit(f"unexpected TCC archive layout: {archive}")
    shutil.copytree(source, out / "tcc", dirs_exist_ok=True)
    shutil.rmtree(staging, ignore_errors=True)


def copy_headers(out: Path) -> None:
    include = out / "include"
    include.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        ROOT / "third_party" / "ndsrecomp" / "recompiler" / "armv4t" / "runtime_arm.h",
        include / "runtime_arm.h",
    )
    shutil.copy2(
        ROOT
        / "third_party"
        / "ndsrecomp"
        / "external"
        / "arm-recomp-core"
        / "common"
        / "runtime_arm_types.h",
        include / "runtime_arm_types.h",
    )
    shutil.copy2(
        ROOT / "third_party" / "ndsrecomp" / "tools" / "compile_live_shards.py",
        out / "compile_live_shards.py",
    )


def copy_licenses(out: Path, downloads: Path) -> None:
    licenses = out / "LICENSES"
    licenses.mkdir(parents=True, exist_ok=True)
    python_license = out / "python" / "LICENSE.txt"
    if python_license.is_file():
        shutil.copy2(python_license, licenses / "Python-LICENSE.txt")
    local_lgpl = ROOT / "licenses" / "LGPL-2.1.txt"
    if local_lgpl.is_file():
        shutil.copy2(local_lgpl, licenses / "LGPL-2.1.txt")
    else:
        lgpl = download(LGPL_URL, downloads / "LGPL-2.1.txt")
        shutil.copy2(lgpl, licenses / "LGPL-2.1.txt")
    (licenses / "TCC-NOTICE.txt").write_text(
        "Tiny C Compiler (TCC) 0.9.27\n"
        "Copyright (C) 2001-2006 Fabrice Bellard\n\n"
        "TCC is free software; you can redistribute it and/or modify it under\n"
        "the terms of the GNU Lesser General Public License as published by the\n"
        "Free Software Foundation; either version 2.1 of the License, or (at\n"
        "your option) any later version. See LGPL-2.1.txt.\n\n"
        "Source: https://repo.or.cz/tinycc.git\n",
        encoding="utf-8",
    )


def verify(out: Path) -> dict:
    python = out / "python" / "python.exe"
    tcc = out / "tcc" / "tcc.exe"
    recompiler = out / "nds_recompile.exe"
    script = out / "compile_live_shards.py"
    include = out / "include" / "runtime_arm.h"
    for path in (python, tcc, recompiler, script, include):
        if not path.is_file():
            raise SystemExit(f"toolchain is incomplete: {path}")
    tcc_banner = subprocess.run(
        [str(tcc), "-v"], capture_output=True, text=True, timeout=30
    )
    banner = (tcc_banner.stdout + tcc_banner.stderr).strip()
    if TCC_VERSION not in banner:
        raise SystemExit(f"unexpected TCC version: {banner}")
    codegen = subprocess.run(
        [str(recompiler), "--codegen-identity"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    identity = codegen.stdout.strip().splitlines()[0] if codegen.stdout.strip() else ""
    if not identity.startswith("nds-codegen-v"):
        raise SystemExit(f"recompiler did not report a codegen identity: {identity}")
    return {
        "python": PYTHON_VERSION,
        "tcc": TCC_VERSION,
        "tcc_banner": banner,
        "recompiler_codegen": identity,
        "tcc_sha256": sha256(tcc),
        "recompiler_sha256": sha256(recompiler),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--recompiler", type=Path, default=DEFAULT_RECOMPILER)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify an already-staged toolchain without downloading",
    )
    args = parser.parse_args(argv)
    out = args.out.resolve()
    if not IS_WINDOWS:
        raise SystemExit(
            "the bundled TCC tier is currently staged for Windows; "
            "Linux players keep the interpreter fallback"
        )
    if args.check:
        print(json.dumps(verify(out), indent=2))
        return 0

    out.mkdir(parents=True, exist_ok=True)
    args.cache.mkdir(parents=True, exist_ok=True)
    copy_python(args.cache, out)
    copy_tcc(args.cache, out)
    shutil.copy2(args.recompiler.resolve(), out / "nds_recompile.exe")
    copy_headers(out)
    copy_licenses(out, args.cache)
    report = verify(out)
    (out / "VERSION.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(f"overlay toolchain: {out}")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
