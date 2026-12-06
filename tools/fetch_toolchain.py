#!/usr/bin/env python3
"""Download the pinned LLVM-MinGW toolchain for release packaging.

    python tools/fetch_toolchain.py
    python tools/fetch_toolchain.py --out work/toolchain/llvm-mingw

The launcher release expects the result at toolchain/llvm-mingw beside
MassAttackLauncher.exe. This is a developer/CI helper, not something the game
downloads at first start.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "20260922"
URL = (
    "https://github.com/mstorsjo/llvm-mingw/releases/download/"
    f"{VERSION}/llvm-mingw-{VERSION}-ucrt-x86_64.zip"
)
DEFAULT_OUT = ROOT / "work" / "toolchain" / "llvm-mingw"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=URL)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--sha256", help="expected SHA-256 of the zip")
    args = parser.parse_args(argv)

    out = args.out.resolve()
    if (out / "bin" / "clang++.exe").is_file():
        print(f"toolchain already present: {out}")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as folder:
        archive = Path(folder) / "llvm-mingw.zip"
        print(f"downloading {args.url}")
        with urllib.request.urlopen(args.url) as response, archive.open("wb") as target:
            shutil.copyfileobj(response, target, length=1 << 20)
        if args.sha256:
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            if digest.lower() != args.sha256.lower():
                raise SystemExit(
                    f"sha256 mismatch: got {digest}, expected {args.sha256}"
                )
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        with zipfile.ZipFile(archive) as bundle:
            names = bundle.namelist()
            prefix = names[0].split("/", 1)[0] + "/" if names else ""
            for name in names:
                if not name.startswith(prefix) or name.endswith("/"):
                    continue
                relative = name[len(prefix) :]
                target = out / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(name) as reader, target.open("wb") as writer:
                    shutil.copyfileobj(reader, writer, length=1 << 20)
    print(f"toolchain: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
