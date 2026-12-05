#!/usr/bin/env python3
"""Ingest the runner's Tier-3 coverage manifests into build seeds.

The runner writes `kirby-coverage-*.json` under `<work>/state/` when a play
session exits cleanly. This wrapper runs the pinned ndsrecomp ingest tool with
the right ROM hash and module images, so the next `build_ndsrecomp.py` pass can
add runtime-alias banks and interpreted-span seeds automatically.

Usage:
    python tools/ingest_coverage.py
    python tools/ingest_coverage.py --work work/ndsrecomp --out work/ndsrecomp/coverage-ingest
    python tools/ingest_coverage.py manifest-part00.json manifest-part01.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORK = ROOT / "work" / "ndsrecomp"
DEFAULT_TOOL = ROOT / "third_party" / "ndsrecomp" / "tools" / "ingest_coverage_manifests.py"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifests", nargs="*", type=Path)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument(
        "--out",
        type=Path,
        help="ingest output directory (default: <work>/coverage-ingest)",
    )
    parser.add_argument("--images", type=Path)
    parser.add_argument("--tool", type=Path, default=DEFAULT_TOOL)
    parser.add_argument("--bank-prefix", default="kma")
    parser.add_argument(
        "--keep",
        action="store_true",
        help="fail instead of replacing an existing ingest output directory",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="regenerate banks and rebuild the runner after ingesting",
    )
    parser.add_argument("--jobs", type=int)
    args = parser.parse_args(argv)

    work = args.work.resolve()
    manifest_path = work / "manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(f"{manifest_path} is missing; run build_ndsrecomp.py first")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rom_sha1 = manifest["rom"]["sha1"]

    manifests = [path.resolve() for path in args.manifests]
    if not manifests:
        manifests = sorted(
            path.resolve()
            for path in (work / "state").glob("*-coverage-*.json")
            if path.is_file()
        )
    if not manifests:
        raise SystemExit(f"no coverage manifests found under {work / 'state'}")

    out = (args.out or (work / "coverage-ingest")).resolve()
    if out.exists():
        if args.keep or not out.is_dir():
            raise SystemExit(f"{out} already exists; pass no --keep to replace it")
        shutil.rmtree(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    images = (args.images or (work / "images")).resolve()
    if not (images / "arm9.bin").is_file():
        raise SystemExit(f"{images} does not contain the extracted module images")

    command = [
        sys.executable,
        str(args.tool.resolve()),
        *[str(path) for path in manifests],
        "--out",
        str(out),
        "--images",
        str(images),
        "--rom-sha1",
        rom_sha1,
        "--bank-prefix",
        args.bank_prefix,
    ]
    print(f"ingesting {len(manifests)} manifest(s) into {out}")
    result = subprocess.run(command, text=True)
    if result.returncode != 0:
        return result.returncode

    report_path = out / "ingest-report.json"
    if report_path.is_file():
        report = json.loads(report_path.read_text(encoding="utf-8"))
        print(
            "aliases: "
            + str(len(report.get("rom_alias_findings", [])))
            + " | banks: "
            + str(report.get("banks_written", 0))
            + " | spans: "
            + str(report.get("span_promotion", {}).get("seeds", 0))
        )
        for finding in report.get("rom_alias_findings", []):
            print(
                f"  {finding.get('module')} @ {finding.get('resident_base')}"
                f" ({finding.get('pages')} pages)"
            )

    if args.rebuild:
        build_info_path = work / "build-info.json"
        if not build_info_path.is_file():
            raise SystemExit(
                f"{build_info_path} is missing; build the runner once before "
                "using --rebuild"
            )
        info = json.loads(build_info_path.read_text(encoding="utf-8"))
        generate = [
            sys.executable,
            str(ROOT / "tools" / "build_ndsrecomp.py"),
            str(manifest["rom"]["path"]),
            "--work",
            str(work),
        ]
        if manifest.get("overlay_count"):
            generate.append("--overlays")
        if manifest.get("rom_only"):
            generate.append("--rom-only")
        recompiler = work / "build" / "Release" / "nds_recompile.exe"
        if recompiler.is_file():
            generate += ["--recompiler", str(recompiler)]
        print("regenerating banks")
        subprocess.run(generate, check=True)
        runner = [
            sys.executable,
            str(ROOT / "tools" / "build_runner.py"),
            "--work",
            str(work),
        ]
        if info.get("toolchain"):
            runner += ["--toolchain", str(info["toolchain"])]
        if info.get("sdl3_prefix"):
            runner += ["--sdl3-prefix", str(info["sdl3_prefix"])]
        if args.jobs:
            runner += ["--jobs", str(args.jobs)]
        print("rebuilding runner")
        subprocess.run(runner, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
