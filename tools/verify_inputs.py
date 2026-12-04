#!/usr/bin/env python3
"""Check local BIOS and firmware dumps against the expected SHA-1 values.

Usage:
    python tools/verify_inputs.py --dir bios
    python tools/verify_inputs.py --dir bios --require-firmware
"""

from __future__ import annotations

import argparse
import hashlib
from dataclasses import dataclass
from pathlib import Path

EXPECTED = {
    "biosnds9.rom": ("bfaac75f101c135e32e2aaf541de6b1be4c8c62d", 4096),
    "biosnds7.rom": ("24f67bdea115a2c847c8813a262502ee1607b7df", 16384),
    "firmware.bin": ("ae22de59fbf3f35ccfbeacaeba6fa87ac5e7b14b", 262144),
}
REQUIRED = ("biosnds9.rom", "biosnds7.rom")


@dataclass
class Result:
    name: str
    state: str
    size: int = 0
    sha1: str = ""


def digest(path: Path) -> tuple[int, str]:
    hasher = hashlib.sha1()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            size += len(chunk)
            hasher.update(chunk)
    return size, hasher.hexdigest()


def check_file(path: Path, name: str) -> Result:
    expected_hash, expected_size = EXPECTED[name]
    if not path.is_file():
        return Result(name, "missing")
    size, actual = digest(path)
    if actual == expected_hash and size == expected_size:
        return Result(name, "ok", size, actual)
    return Result(name, "mismatch", size, actual)


def alternatives(folder: Path) -> list[Result]:
    results: list[Result] = []
    for path in sorted(folder.glob("firmware*.bin")):
        if path.name == "firmware.bin":
            continue
        size, actual = digest(path)
        results.append(Result(path.name, "alternate", size, actual))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=Path("bios"))
    parser.add_argument(
        "--require-firmware",
        action="store_true",
        help="treat a missing or mismatched firmware.bin as an error",
    )
    args = parser.parse_args(argv)

    results = [check_file(args.dir / name, name) for name in EXPECTED]
    errors = 0
    for result in results:
        if result.state == "ok":
            print(f"  OK        {result.name}  {result.size} bytes  {result.sha1}")
        elif result.state == "missing":
            print(f"  MISSING   {result.name}")
        else:
            print(
                f"  MISMATCH  {result.name}  {result.size} bytes  {result.sha1}"
            )

    for result in alternatives(args.dir):
        print(
            f"  ALTERNATE {result.name}  {result.size} bytes  {result.sha1}  "
            "(not the verified image)"
        )

    for result in results:
        if result.name in REQUIRED and result.state != "ok":
            errors += 1
        if result.name == "firmware.bin" and args.require_firmware and result.state != "ok":
            errors += 1

    if errors:
        print(f"{errors} required input(s) missing or mismatched")
        return 1
    print("required BIOS inputs are present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
