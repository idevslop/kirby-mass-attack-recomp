#!/usr/bin/env python3
"""Generate ndsrecomp title configs and recompiled banks from a ROM.

This is the first half of the native backend integration:

1. extract the ARM9/ARM7 images (and optionally every overlay) into work/,
2. write ndsrecomp TOML configs with the image SHA-1 and boot-trace seeds,
3. build the pinned nds_recompile tool,
4. emit C banks for the runner.

No ROM-derived output is written outside work/, which is ignored by Git.

Usage:
    python tools/build_ndsrecomp.py "Kirby Mass Attack (USA).nds"
    python tools/build_ndsrecomp.py rom.nds --overlays
    python tools/build_ndsrecomp.py rom.nds --rom-only --work work/ndsrecomp-rom
    python tools/build_ndsrecomp.py rom.nds --skip-build --recompiler path
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from nds_image import NdsImage, Overlay

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FRAMEWORK = ROOT / "third_party" / "ndsrecomp"
DEFAULT_WORK = ROOT / "work" / "ndsrecomp"
MSVC_PATCH = ROOT / "patches" / "ndsrecomp" / "0001-arm-core-msvc-popcount.patch"
FINDER_RE = re.compile(r"\[finder\] functions=(\d+) \(arm=(\d+) thumb=(\d+)\)")


@dataclass
class ImageSpec:
    key: str
    name: str
    bank: str
    cpu: str
    isa: str
    base: int
    entry: int
    data: bytes
    seeds: list[tuple[int, str]]
    entry_mode: str = "arm"


def sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def seed_from_pointer(pointer: int) -> tuple[int, str]:
    return pointer & ~1, "thumb" if pointer & 1 else "arm"


def arm9_spec(image: NdsImage, seeds: list[tuple[int, str]]) -> ImageSpec:
    header = image.header["arm9"]
    data = image.arm9_data
    return ImageSpec(
        key="arm9",
        name=f"{image.title} ARM9",
        bank="kma_arm9_main",
        cpu="arm9",
        isa="armv5te",
        base=int(header["ram_address"]),
        entry=int(header["entry"]),
        data=data,
        seeds=seeds,
    )


def arm7_spec(image: NdsImage, seeds: list[tuple[int, str]]) -> ImageSpec:
    header = image.header["arm7"]
    data = image.arm7_data
    return ImageSpec(
        key="arm7",
        name=f"{image.title} ARM7",
        bank="kma_arm7_main",
        cpu="arm7",
        isa="armv4t",
        base=int(header["ram_address"]),
        entry=int(header["entry"]),
        data=data,
        seeds=seeds,
    )


def overlay_spec(image: NdsImage, overlay: Overlay) -> ImageSpec:
    data = image.overlay_bytes(overlay)
    seeds = [
        seed_from_pointer(pointer)
        for pointer in image.overlay_init_pointers(overlay)
        if (pointer & ~1) != 0
        and overlay.ram_address <= (pointer & ~1) < overlay.ram_address + len(data)
    ]
    entry = seeds[0][0] if seeds else overlay.ram_address
    entry_mode = seeds[0][1] if seeds else "arm"
    return ImageSpec(
        key=f"overlay_{overlay.id:02d}",
        name=f"{image.title} overlay {overlay.id:02d}",
        bank=f"kma_arm9_ov{overlay.id:02d}",
        cpu="arm9",
        isa="armv5te",
        base=overlay.ram_address,
        entry=entry,
        data=data,
        seeds=seeds,
        entry_mode=entry_mode,
    )


def traced_seeds(image: NdsImage, cpu: str) -> list[tuple[int, str]]:
    """Reuse the static boot tracer as an additional seed source."""
    try:
        import boot_trace
    except Exception:
        return []
    if not boot_trace.HAVE_CAPSTONE:
        return []
    try:
        payload = boot_trace.analyze(image, skip_overlays=True, samples=0)
    except Exception:
        return []
    seeds: list[tuple[int, str]] = []
    for function in payload[cpu]["functions"]:
        if function["quality"] in ("clean", "indirect"):
            seeds.append((int(function["address"]), str(function["mode"])))
    return seeds


def render_config(spec: ImageSpec) -> str:
    lines = [
        "[program]",
        f'name = "{spec.name}"',
        f'id = "{spec.bank}"',
        f'cpu = "{spec.cpu}"',
        f'isa = "{spec.isa}"',
        f"load_address = 0x{spec.base:08X}",
        f"size = 0x{len(spec.data):08X}",
        f"entry_pc = 0x{spec.entry:08X}",
        "",
        "[identity]",
        f'sha1 = "{sha1(spec.data)}"',
        "",
    ]
    seen: set[tuple[int, str]] = set()
    for address, mode in [(spec.entry, spec.entry_mode)] + spec.seeds:
        if (address, mode) in seen:
            continue
        seen.add((address, mode))
        lines += [
            "[[entry_point]]",
            f"addr = 0x{address:08X}",
            f'mode = "{mode}"',
            'kind = "static_trace"',
            "",
        ]
    return "\n".join(lines)


def find_recompiler(build_dir: Path) -> Path | None:
    names = ["nds_recompile.exe", "nds_recompile"]
    roots = [build_dir, build_dir / "Release", build_dir / "RelWithDebInfo"]
    for root in roots:
        for name in names:
            candidate = root / name
            if candidate.is_file():
                return candidate
    return None


def apply_msvc_patch(framework: Path) -> None:
    target = framework / "external" / "arm-recomp-core" / "common" / "interpreter_impl.h"
    if not target.is_file():
        raise RuntimeError(
            "arm-recomp-core submodule is missing; run "
            "`git submodule update --init --recursive`"
        )
    if "__builtin_popcount" not in target.read_text(encoding="utf-8", errors="ignore"):
        return
    if not MSVC_PATCH.is_file():
        raise RuntimeError(f"missing local patch: {MSVC_PATCH}")
    subprocess.run(
        ["git", "apply", str(MSVC_PATCH)],
        cwd=target.parents[1],
        check=True,
    )
    print("applied local MSVC popcount patch to arm-recomp-core")


def build_recompiler(
    framework: Path, build_dir: Path, jobs: int, generator: str | None
) -> Path:
    apply_msvc_patch(framework)
    if not (framework / "recompiler" / "CMakeLists.txt").is_file():
        raise RuntimeError(f"ndsrecomp framework not found at {framework}")

    configure = [
        "cmake",
        "-S",
        str(framework / "recompiler"),
        "-B",
        str(build_dir),
        "-DCMAKE_BUILD_TYPE=Release",
    ]
    if generator:
        configure += ["-G", generator]
    subprocess.run(configure, check=True)

    build = [
        "cmake",
        "--build",
        str(build_dir),
        "--config",
        "Release",
        "--target",
        "nds_recompile",
        "--parallel",
        str(jobs),
    ]
    subprocess.run(build, check=True)

    recompiler = find_recompiler(build_dir)
    if recompiler is None:
        raise RuntimeError(f"nds_recompile was not produced under {build_dir}")
    return recompiler


def emit_bank(
    recompiler: Path,
    config: Path,
    image: Path,
    out_dir: Path,
    bank: str,
    shards: int,
    validate: bool = True,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    command = [
        str(recompiler),
        "--config",
        str(config),
        "--bin",
        str(image),
        "--out",
        str(out_dir),
        "--bank",
        bank,
        "--shards",
        str(shards),
    ]
    if validate:
        command.append("--validate-live-bytes")
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        tail = "\n".join((result.stdout + result.stderr).splitlines()[-30:])
        raise RuntimeError(f"{bank} failed:\n{tail}")
    match = FINDER_RE.search(result.stdout)
    stats = {
        "functions": int(match.group(1)) if match else None,
        "arm": int(match.group(2)) if match else None,
        "thumb": int(match.group(3)) if match else None,
    }
    return stats


def write_spec(work: Path, spec: ImageSpec) -> tuple[Path, Path]:
    image_path = work / "images" / f"{spec.key}.bin"
    config_path = work / "configs" / f"{spec.key}.toml"
    image_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    image_path.write_bytes(spec.data)
    config_path.write_text(render_config(spec), encoding="utf-8")
    return config_path, image_path


def platform_banks(
    recompiler: Path,
    framework: Path,
    bios_dir: Path,
    out_dir: Path,
    rom_only: bool = False,
) -> list[dict]:
    """Emit the BIOS and FreeBIOS banks the runner always lists."""
    records: list[dict] = []
    if rom_only:
        # The runner links g_dispatch_arm9_bios/g_dispatch_arm7_bios even when
        # --freebios is used. Build those two banks from the BSD FreeBIOS image
        # so a ROM-only install does not need retail BIOS dumps.
        for cpu in (9, 7):
            config = framework / "bios" / f"freebios{cpu}.toml"
            image = framework / "third_party" / "freebios" / f"drastic_bios_arm{cpu}.bin"
            if not config.is_file() or not image.is_file():
                raise RuntimeError(
                    f"ROM-only build needs {image}; initialize third_party/freebios"
                )
            print(f"  emitting arm{cpu}_bios (FreeBIOS placeholder)")
            stats = emit_bank(
                recompiler,
                config,
                image,
                out_dir,
                f"arm{cpu}_bios",
                1,
                validate=False,
            )
            records.append(
                {
                    "kind": "bios-placeholder",
                    "bank": f"arm{cpu}_bios",
                    "sha1": sha1(image.read_bytes()),
                    "size": image.stat().st_size,
                    **stats,
                }
            )
    else:
        for cpu, bios_name in ((9, "biosnds9.rom"), (7, "biosnds7.rom")):
            config = framework / "bios" / f"biosnds{cpu}.toml"
            image = bios_dir / bios_name
            if not config.is_file() or not image.is_file():
                print(f"  skipping arm{cpu}_bios (missing {image})")
                continue
            print(f"  emitting arm{cpu}_bios")
            stats = emit_bank(
                recompiler,
                config,
                image,
                out_dir,
                f"arm{cpu}_bios",
                1,
                validate=False,
            )
            records.append(
                {
                    "kind": "bios",
                    "bank": f"arm{cpu}_bios",
                    "sha1": sha1(image.read_bytes()),
                    "size": image.stat().st_size,
                    **stats,
                }
            )

    for cpu in (9, 7):
        config = framework / "bios" / f"freebios{cpu}.toml"
        image = framework / "third_party" / "freebios" / f"drastic_bios_arm{cpu}.bin"
        if not config.is_file() or not image.is_file():
            print(
                f"  skipping freebios_arm{cpu} "
                "(initialize third_party/freebios to generate it)"
            )
            continue
        print(f"  emitting freebios_arm{cpu}")
        stats = emit_bank(
            recompiler,
            config,
            image,
            out_dir,
            f"freebios_arm{cpu}",
            1,
            validate=False,
        )
        records.append(
            {
                "kind": "freebios",
                "bank": f"freebios_arm{cpu}",
                "sha1": sha1(image.read_bytes()),
                "size": image.stat().st_size,
                **stats,
            }
        )
    return records


def framework_identity(framework: Path) -> dict:
    version = "unknown"
    version_path = framework / "VERSION"
    if version_path.is_file():
        version = version_path.read_text(encoding="utf-8").strip()
    commit = "unknown"
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(framework), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        pass
    return {"version": version, "commit": commit}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--framework", type=Path, default=DEFAULT_FRAMEWORK)
    parser.add_argument("--overlays", action="store_true", help="also emit overlay banks")
    parser.add_argument(
        "--overlay-limit",
        type=int,
        default=0,
        help="limit overlay banks (0 = all)",
    )
    parser.add_argument("--jobs", type=int, default=max(1, os.cpu_count() or 2))
    parser.add_argument("--generator", help="optional CMake generator")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument(
        "--bios-dir",
        type=Path,
        default=ROOT / "bios",
        help="directory holding biosnds9.rom and biosnds7.rom",
    )
    parser.add_argument(
        "--skip-platform",
        action="store_true",
        help="do not emit the BIOS/FreeBIOS runner banks",
    )
    parser.add_argument(
        "--rom-only",
        action="store_true",
        help="build without retail BIOS dumps; use FreeBIOS placeholders",
    )
    parser.add_argument(
        "--recompiler",
        type=Path,
        help="use an existing nds_recompile instead of building one",
    )
    args = parser.parse_args(argv)

    if not args.rom.is_file():
        parser.error(f"file not found: {args.rom}")
    work = args.work.resolve()
    framework = args.framework.resolve()
    work.mkdir(parents=True, exist_ok=True)

    image = NdsImage(args.rom)
    print(f"{image.title} ({image.game_code})")

    arm9_seeds = traced_seeds(image, "arm9")
    arm7_seeds = traced_seeds(image, "arm7")
    specs = [arm9_spec(image, arm9_seeds), arm7_spec(image, arm7_seeds)]

    overlay_specs: list[ImageSpec] = []
    if args.overlays:
        for overlay in image.overlays:
            if overlay.compressed:
                print(f"  skipping compressed overlay {overlay.id}")
                continue
            overlay_specs.append(overlay_spec(image, overlay))
            if args.overlay_limit and len(overlay_specs) >= args.overlay_limit:
                break

    if args.recompiler:
        recompiler = args.recompiler.resolve()
    elif args.skip_build:
        recompiler = find_recompiler(work / "build")
        if recompiler is None:
            raise SystemExit("--skip-build needs a previously built nds_recompile")
    else:
        print("building nds_recompile")
        recompiler = build_recompiler(
            framework, work / "build", args.jobs, args.generator
        )
    print(f"recompiler: {recompiler}")

    generated = work / "generated" / "title"
    records: list[dict] = []
    for spec, shards in [(spec, 4) for spec in specs] + [
        (spec, 2) for spec in overlay_specs
    ]:
        config_path, image_path = write_spec(work, spec)
        print(f"  emitting {spec.bank}")
        stats = emit_bank(
            recompiler, config_path, image_path, generated, spec.bank, shards
        )
        records.append(
            {
                "kind": spec.key,
                "bank": spec.bank,
                "sha1": sha1(spec.data),
                "size": len(spec.data),
                "base": spec.base,
                "entry": spec.entry,
                "seeds": len(spec.seeds) + 1,
                **stats,
            }
        )

    platform_generated = work / "generated" / "banks"
    platform_records: list[dict] = []
    if not args.skip_platform:
        platform_records = platform_banks(
            recompiler,
            framework,
            args.bios_dir.resolve(),
            platform_generated,
            rom_only=args.rom_only,
        )

    manifest = {
        "framework": framework_identity(framework),
        "rom": {
            "file": image.path.name,
            "path": str(image.path.resolve()),
            "title": image.title,
            "game_code": image.game_code,
            "sha1": sha1(image.raw),
        },
        "generated": str(generated),
        "platform_generated": str(platform_generated),
        "images": records,
        "platform_banks": platform_records,
        "overlay_count": len(overlay_specs),
        "rom_only": bool(args.rom_only),
    }
    manifest_path = work / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"wrote {manifest_path}")
    print(f"banks: {generated}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
