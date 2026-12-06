#!/usr/bin/env python3
"""Inspect, export, import and back up the cartridge save.

The port uses a raw 256 KiB flash image at ``<work>/state/kirby.sav``. This
tool moves that image in and out without touching the loaded game:

    python tools/save_tool.py info
    python tools/save_tool.py export --out kirby-backup.sav
    python tools/save_tool.py import --in kirby-backup.sav
    python tools/save_tool.py backup

Imported files can be raw 256 KiB `.sav` images or Action Replay Max DS
`.duc` files; the payload is extracted automatically. The previous save is
copied to a timestamped `.bak-*` file before an import overwrites it.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
from datetime import datetime
from pathlib import Path

from runtime_paths import data_root

ROOT = data_root()
DEFAULT_WORK = ROOT / "work" / "ndsrecomp"
SAVE_SIZE = 262144


def resolve_save(work: Path, save: Path | None) -> Path:
    return save.resolve() if save else (work / "state" / "kirby.sav").resolve()


def describe(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"save not found: {path}")
    data = path.read_bytes()
    return {
        "path": str(path),
        "size": len(data),
        "sha1": hashlib.sha1(data).hexdigest(),
        "modified": datetime.fromtimestamp(path.stat().st_mtime).isoformat(
            timespec="seconds"
        ),
        "blank": all(value == 0xFF for value in data[:0x100]),
    }


def timestamped(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = path.with_name(f"{path.name}.bak-{stamp}")
    counter = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.bak-{stamp}-{counter}")
        counter += 1
    return candidate


def export_save(source: Path, destination: Path) -> Path:
    if not source.is_file():
        raise SystemExit(f"save not found: {source}")
    if source.resolve() == destination.resolve():
        raise SystemExit("source and destination are the same file")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    return destination


def read_save_payload(path: Path) -> bytes:
    """Return the 256 KiB save payload, accepting raw .sav and AR .duc."""
    if not path.is_file():
        raise SystemExit(f"import file not found: {path}")
    data = path.read_bytes()
    if len(data) == SAVE_SIZE:
        return data
    # Action Replay Max DS .duc files carry a small header before the raw
    # flash image. The game save itself starts at the "wadogo" magic.
    offset = data.find(b"wadogo")
    if offset >= 0 and len(data) - offset >= SAVE_SIZE:
        return data[offset : offset + SAVE_SIZE]
    raise SystemExit(
        f"{path} is {len(data)} bytes and does not contain a {SAVE_SIZE}-byte save"
    )


def import_save(source: Path, destination: Path) -> Path | None:
    payload = read_save_payload(source)
    backup = None
    if destination.is_file():
        backup = timestamped(destination)
        shutil.copy2(destination, backup)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(payload)
    return backup


def backup_save(source: Path) -> Path:
    if not source.is_file():
        raise SystemExit(f"save not found: {source}")
    destination = timestamped(source)
    shutil.copy2(source, destination)
    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--save", type=Path, help="override the save path")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("info", help="print size, SHA-1 and timestamp")
    export = sub.add_parser("export", help="copy the save to another path")
    export.add_argument("--out", type=Path, required=True)
    import_ = sub.add_parser("import", help="replace the save from a raw image")
    import_.add_argument("--in", dest="source", type=Path, required=True)
    sub.add_parser("backup", help="copy the save to a timestamped backup")

    args = parser.parse_args(argv)
    save = resolve_save(args.work, args.save)

    if args.command == "info":
        info = describe(save)
        for key, value in info.items():
            print(f"{key}: {value}")
        return 0
    if args.command == "export":
        destination = export_save(save, args.out.resolve())
        print(f"exported {save} -> {destination}")
        return 0
    if args.command == "import":
        backup = import_save(args.source.resolve(), save)
        if backup:
            print(f"backed up previous save to {backup}")
        print(f"imported {args.source.resolve()} -> {save}")
        return 0
    if args.command == "backup":
        destination = backup_save(save)
        print(f"backed up {save} -> {destination}")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
