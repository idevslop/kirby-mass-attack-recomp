#!/usr/bin/env python3
"""Static boot tracer for Nintendo DS images.

The tracer disassembles the ARM9 and ARM7 entry points, follows direct calls
and tail branches, records SVC sites and PC-relative literals, and walks the
static-initializer pointers of every ARM9 overlay. It does not execute guest
code and it does not need a BIOS or firmware dump.

Usage:
    python tools/boot_trace.py "Kirby Mass Attack (USA).nds"
    python tools/boot_trace.py rom.nds --out work/boot-trace --skip-overlays

The report is written under work/ by default, which is ignored by Git.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

try:
    from capstone import (
        CS_ARCH_ARM,
        CS_GRP_CALL,
        CS_GRP_JUMP,
        CS_GRP_RET,
        CS_MODE_ARM,
        CS_MODE_LITTLE_ENDIAN,
        CS_MODE_THUMB,
        CS_OP_IMM,
        Cs,
    )
except ImportError:  # pragma: no cover - exercised when capstone is absent
    Cs = None  # type: ignore[assignment]
    CS_ARCH_ARM = CS_GRP_CALL = CS_GRP_JUMP = CS_GRP_RET = 0
    CS_MODE_ARM = CS_MODE_LITTLE_ENDIAN = CS_MODE_THUMB = CS_OP_IMM = 0

from nds_image import NdsImage, Overlay, classify_address

HAVE_CAPSTONE = Cs is not None

PC_LITERAL_RE = re.compile(r"\[pc(?:,\s*#(-?0x[0-9a-fA-F]+|-?\d+))?\]")
PC_TOKEN_RE = re.compile(r"\bpc\b")

DEFAULT_MAX_FUNCTIONS = 256
DEFAULT_MAX_INSTRUCTIONS = 2048
DEFAULT_MAX_OVERLAY_FUNCTIONS = 48
DEFAULT_SAMPLES = 8


@dataclass
class ImageView:
    name: str
    base: int
    data: bytes

    def contains(self, address: int) -> bool:
        return self.base <= address < self.base + len(self.data)

    def offset(self, address: int) -> int:
        return address - self.base

    def read_u32(self, address: int) -> int | None:
        offset = self.offset(address)
        if 0 <= offset <= len(self.data) - 4:
            return int.from_bytes(self.data[offset : offset + 4], "little")
        return None


@dataclass
class Instruction:
    address: int
    mode: str
    mnemonic: str
    operands: str

    @property
    def text(self) -> str:
        return f"{self.mnemonic} {self.operands}".strip()


@dataclass
class Literal:
    instruction: int
    address: int
    value: int
    kind: str


@dataclass
class Seed:
    address: int
    mode: str
    reason: str


@dataclass
class FunctionTrace:
    address: int
    mode: str
    end: int
    termination: str
    instructions: int = 0
    calls: list[tuple[int, str]] = field(default_factory=list)
    tails: list[tuple[int, str]] = field(default_factory=list)
    svcs: list[int] = field(default_factory=list)
    literals: list[Literal] = field(default_factory=list)
    sample: list[Instruction] = field(default_factory=list)


@dataclass
class TraceResult:
    image: ImageView
    seeds: list[Seed]
    functions: list[FunctionTrace] = field(default_factory=list)
    external_calls: Counter[int] = field(default_factory=Counter)
    instruction_count: int = 0

    @property
    def function_count(self) -> int:
        return len(self.functions)

    @property
    def svc_count(self) -> int:
        return sum(len(function.svcs) for function in self.functions)

    @property
    def call_count(self) -> int:
        return sum(len(function.calls) for function in self.functions)


class Tracer:
    def __init__(
        self,
        image: ImageView,
        max_functions: int = DEFAULT_MAX_FUNCTIONS,
        max_instructions: int = DEFAULT_MAX_INSTRUCTIONS,
        samples: int = DEFAULT_SAMPLES,
    ) -> None:
        self.image = image
        self.max_functions = max_functions
        self.max_instructions = max_instructions
        self.samples = samples
        self.arm = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
        self.thumb = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
        self.arm.detail = True
        self.thumb.detail = True

    def run(self, seeds: list[Seed]) -> TraceResult:
        result = TraceResult(self.image, seeds)
        pending: deque[Seed] = deque(seeds)
        visited: set[int] = set()
        while pending and len(result.functions) < self.max_functions:
            seed = pending.popleft()
            if seed.address in visited:
                continue
            if not self.image.contains(seed.address):
                result.external_calls[seed.address] += 1
                continue
            visited.add(seed.address)
            function = self._trace_function(seed)
            if function is None:
                continue
            result.functions.append(function)
            result.instruction_count += function.instructions
            for target, mode in self._followable(function):
                if target in visited:
                    continue
                if self.image.contains(target):
                    pending.append(Seed(target, mode, f"call from 0x{function.address:08X}"))
                else:
                    result.external_calls[target] += 1
        return result

    def _followable(self, function: FunctionTrace) -> list[tuple[int, str]]:
        targets: list[tuple[int, str]] = []
        for target, mode in function.calls:
            targets.append((target, mode))
        for target, mode in function.tails:
            targets.append((target, mode))
        return [(target & ~1, mode) for target, mode in targets]

    def _trace_function(self, seed: Seed) -> FunctionTrace | None:
        engine = self.arm if seed.mode == "arm" else self.thumb
        code = self.image.data[self.image.offset(seed.address) :]
        function = FunctionTrace(
            address=seed.address,
            mode=seed.mode,
            end=seed.address,
            termination="limit",
        )
        count = 0
        terminated = False
        register_values: dict[str, int] = {}
        for instruction in engine.disasm(code, seed.address):
            count += 1
            function.end = instruction.address + instruction.size
            if len(function.sample) < self.samples:
                function.sample.append(
                    Instruction(
                        instruction.address,
                        seed.mode,
                        instruction.mnemonic,
                        instruction.op_str,
                    )
                )

            loaded = self._pc_literal(instruction, seed.mode)
            if loaded is not None:
                dest, literal_address, value = loaded
                function.literals.append(
                    Literal(instruction.address, literal_address, value, "value")
                )
                register_values[dest] = value
            else:
                try:
                    _read, written = instruction.regs_access()
                except Exception:  # pragma: no cover - capstone edge case
                    written = []
                for register_id in written:
                    name = instruction.reg_name(register_id)
                    if name:
                        register_values.pop(name, None)

            groups = instruction.groups
            if CS_GRP_RET in groups or self._is_return(instruction):
                function.termination = "ret"
                terminated = True
                break

            if instruction.mnemonic.startswith("svc"):
                immediate = self._immediate(instruction)
                if immediate is not None:
                    function.svcs.append(immediate & 0xFFFFFF)

            if CS_GRP_CALL in groups:
                target = self._immediate(instruction)
                if target is not None:
                    target &= ~1
                    if target:
                        call_mode = seed.mode
                        if instruction.mnemonic.startswith("blx"):
                            call_mode = "thumb" if seed.mode == "arm" else "arm"
                        function.calls.append((target, call_mode))
                elif instruction.mnemonic.startswith("blx"):
                    register = instruction.op_str.strip()
                    value = register_values.get(register)
                    if value:
                        function.calls.append(
                            (value & ~1, "thumb" if value & 1 else "arm")
                        )
                continue

            if instruction.mnemonic in ("b", "b.w"):
                target = self._immediate(instruction)
                if target is not None:
                    if target <= instruction.address:
                        function.termination = "loop"
                    else:
                        function.tails.append((target, seed.mode))
                        function.termination = "tail"
                else:
                    function.termination = "jump"
                terminated = True
                break

            if CS_GRP_JUMP in groups:
                # Conditional branches stay inside the function; indirect
                # jumps (bx rN, mov pc, rN, tbb) end our linear walk. A
                # PC-relative load into a register followed by bx/blx is the
                # common ARM9 crt0 handoff, so resolve that one pattern.
                mnemonic = instruction.mnemonic
                operands = instruction.op_str.replace(" ", "")
                if mnemonic.startswith("bx"):
                    register = instruction.op_str.strip()
                    value = register_values.get(register)
                    if value is not None:
                        function.tails.append(
                            (value, "thumb" if value & 1 else "arm")
                        )
                        function.termination = "tail"
                    else:
                        function.termination = "jump"
                    terminated = True
                    break
                if mnemonic.startswith("ldr") and operands.startswith("pc,"):
                    loaded_value = register_values.get("pc")
                    if loaded_value is not None:
                        function.tails.append(
                            (loaded_value, "thumb" if loaded_value & 1 else "arm")
                        )
                        function.termination = "tail"
                    else:
                        function.termination = "jump"
                    terminated = True
                    break
                if (
                    mnemonic.startswith(("tbb", "tbh"))
                    or (mnemonic.startswith(("mov", "add", "sub")) and operands.startswith("pc,"))
                ):
                    function.termination = "jump"
                    terminated = True
                    break

            if instruction.mnemonic.startswith("udf"):
                function.termination = "undefined"
                terminated = True
                break

            if count >= self.max_instructions:
                function.termination = "limit"
                terminated = True
                break

        if not terminated:
            if count >= self.max_instructions:
                function.termination = "limit"
            elif function.end >= self.image.base + len(self.image.data):
                function.termination = "end"
            else:
                function.termination = "decode"

        function.instructions = count
        if count == 0:
            return None
        return function

    @staticmethod
    def _is_return(instruction) -> bool:
        mnemonic = instruction.mnemonic
        operands = instruction.op_str.replace(" ", "")
        if mnemonic.startswith("bx") and operands == "lr":
            return True
        if mnemonic.startswith("pop") and PC_TOKEN_RE.search(instruction.op_str):
            return True
        if mnemonic.startswith("mov") and operands == "pc,lr":
            return True
        return False

    def _immediate(self, instruction) -> int | None:
        for operand in instruction.operands:
            if operand.type == CS_OP_IMM:
                return int(operand.imm) & 0xFFFFFFFF
        return None

    def _pc_literal(self, instruction, mode: str) -> tuple[str, int, int] | None:
        if not instruction.mnemonic.startswith("ldr"):
            return None
        match = PC_LITERAL_RE.search(instruction.op_str)
        if not match:
            return None
        destination = instruction.op_str.split(",", 1)[0].strip()
        if not destination:
            return None
        displacement = int(match.group(1), 0) if match.group(1) else 0
        if mode == "arm":
            address = instruction.address + 8 + displacement
        else:
            address = ((instruction.address + 4) & ~3) + displacement
        value = self.image.read_u32(address)
        if value is None:
            return None
        return destination, address, value


def build_views(image: NdsImage) -> tuple[ImageView, ImageView]:
    arm9 = ImageView("arm9", image.arm9_base, image.arm9_data)
    arm7 = ImageView("arm7", image.arm7_base, image.arm7_data)
    return arm9, arm7


def overlay_view(image: NdsImage, overlay: Overlay) -> ImageView:
    return ImageView(f"overlay{overlay.id:02d}", overlay.ram_address, image.overlay_bytes(overlay))


def seed_from_pointer(pointer: int, reason: str) -> Seed:
    return Seed(pointer & ~1, "thumb" if pointer & 1 else "arm", reason)


def analyze(
    image: NdsImage,
    max_functions: int = DEFAULT_MAX_FUNCTIONS,
    max_instructions: int = DEFAULT_MAX_INSTRUCTIONS,
    max_overlay_functions: int = DEFAULT_MAX_OVERLAY_FUNCTIONS,
    samples: int = DEFAULT_SAMPLES,
    skip_overlays: bool = False,
) -> dict:
    arm9_view, arm7_view = build_views(image)
    arm9_header = image.header["arm9"]
    arm7_header = image.header["arm7"]

    arm9_result = Tracer(arm9_view, max_functions, max_instructions, samples).run(
        [Seed(int(arm9_header["entry"]), "arm", "ARM9 entry")]
    )
    arm7_result = Tracer(arm7_view, max_functions, max_instructions, samples).run(
        [Seed(int(arm7_header["entry"]), "arm", "ARM7 entry")]
    )

    overlay_payloads: list[dict] = []
    overlay_functions = 0
    overlay_instructions = 0
    overlay_svcs = 0
    if not skip_overlays:
        for overlay in image.overlays:
            pointers = image.overlay_init_pointers(overlay)
            overlay_data = image.overlay_bytes(overlay)
            file_end = overlay.ram_address + len(overlay_data)
            valid = [
                pointer
                for pointer in pointers
                if (pointer & ~1) != 0
                and overlay.ram_address <= (pointer & ~1) < file_end
            ]
            if not valid:
                overlay_payloads.append(
                    {
                        "id": overlay.id,
                        "ram_address": overlay.ram_address,
                        "ram_size": overlay.ram_size,
                        "bss_size": overlay.bss_size,
                        "init_start": overlay.init_start,
                        "init_end": overlay.init_end,
                        "file_id": overlay.file_id,
                        "file_name": overlay_filename(overlay),
                        "path": overlay.path,
                        "compressed": overlay.compressed,
                        "init_pointers": pointers,
                        "seeds": [],
                        "functions": [],
                    }
                )
                continue
            view = overlay_view(image, overlay)
            seeds = [
                seed_from_pointer(pointer, f"overlay {overlay.id} init")
                for pointer in valid
            ]
            result = Tracer(
                view, max_overlay_functions, max_instructions, samples
            ).run(seeds)
            overlay_functions += result.function_count
            overlay_instructions += result.instruction_count
            overlay_svcs += result.svc_count
            overlay_payloads.append(
                {
                    "id": overlay.id,
                    "ram_address": overlay.ram_address,
                    "ram_size": overlay.ram_size,
                    "bss_size": overlay.bss_size,
                    "init_start": overlay.init_start,
                    "init_end": overlay.init_end,
                    "file_id": overlay.file_id,
                    "file_name": overlay_filename(overlay),
                    "path": overlay.path,
                    "compressed": overlay.compressed,
                    "init_pointers": pointers,
                    "seeds": [seed.address for seed in seeds],
                    "functions": [
                        function_payload(function, image)
                        for function in result.functions
                    ],
                    "external_calls": {
                        f"0x{address:08X}": count
                        for address, count in result.external_calls.most_common(16)
                    },
                }
            )

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rom": {
            "file": image.path.name,
            "title": image.title,
            "game_code": image.game_code,
            "size": len(image.raw),
        },
        "arm9": trace_payload(arm9_result, image),
        "arm7": trace_payload(arm7_result, image),
        "overlays": overlay_payloads,
        "totals": {
            "overlay_count": len(image.overlays),
            "overlay_functions": overlay_functions,
            "overlay_instructions": overlay_instructions,
            "overlay_svcs": overlay_svcs,
        },
    }
    return payload


def overlay_filename(overlay: Overlay) -> str:
    return f"overlay_{overlay.id:04d}.bin"


def trace_payload(result: TraceResult, image: NdsImage) -> dict:
    arm9 = (image.arm9_base, int(image.header["arm9"]["size"]))
    arm7 = (image.arm7_base, int(image.header["arm7"]["size"]))
    svc_histogram: Counter[int] = Counter()
    for function in result.functions:
        svc_histogram.update(function.svcs)

    external: dict[str, int] = {}
    unmapped = 0
    for address, count in result.external_calls.most_common(16):
        if classify_address(address, arm9, arm7) == "value":
            unmapped += count
        else:
            external[f"0x{address:08X}"] = count

    return {
        "image": result.image.name,
        "base": result.image.base,
        "seed": result.seeds[0].address if result.seeds else None,
        "functions": [function_payload(function, image) for function in result.functions],
        "external_calls": external,
        "unmapped_calls": unmapped,
        "stats": {
            "functions": result.function_count,
            "instructions": result.instruction_count,
            "calls": result.call_count,
            "svcs": result.svc_count,
            "svc_histogram": {f"0x{number:02X}": count for number, count in svc_histogram.most_common()},
        },
    }


def function_quality(function: FunctionTrace) -> str:
    if function.instructions <= 1:
        return "short"
    if function.termination in ("ret", "tail", "loop"):
        return "clean"
    if function.termination == "jump":
        return "indirect"
    return "unterminated"


def function_payload(function: FunctionTrace, image: NdsImage) -> dict:
    arm9 = (image.arm9_base, int(image.header["arm9"]["size"]))
    arm7 = (image.arm7_base, int(image.header["arm7"]["size"]))
    return {
        "address": function.address,
        "mode": function.mode,
        "end": function.end,
        "instructions": function.instructions,
        "termination": function.termination,
        "quality": function_quality(function),
        "calls": [target for target, _mode in function.calls],
        "call_modes": [mode for _target, mode in function.calls],
        "tails": [target for target, _mode in function.tails],
        "svcs": function.svcs,
        "literals": [
            {
                "instruction": literal.instruction,
                "address": literal.address,
                "value": literal.value,
                "kind": classify_address(literal.value, arm9, arm7),
            }
            for literal in function.literals
        ],
        "sample": [
            {
                "address": item.address,
                "text": item.text,
            }
            for item in function.sample
        ],
    }


# -- markdown -----------------------------------------------------------


def markdown(payload: dict, top: int = 25) -> str:
    rom = payload["rom"]
    lines = [
        f"# Boot trace: {rom['title']} `{rom['game_code']}`",
        "",
        f"Generated {payload['generated_utc']} from `{rom['file']}`.",
        "",
        "> Static analysis only. No guest code is executed.",
        "",
        "## Summary",
        "",
        "| image | seed | functions | instructions | calls | SVC sites |",
        "|---|---|---|---|---|---|",
    ]
    for key in ("arm9", "arm7"):
        trace = payload[key]
        stats = trace["stats"]
        seed = f"`0x{trace['seed']:08X}`" if trace["seed"] is not None else "—"
        lines.append(
            f"| {key.upper()} | {seed} | {stats['functions']} | "
            f"{stats['instructions']} | {stats['calls']} | {stats['svcs']} |"
        )
    totals = payload["totals"]
    lines += [
        f"| overlays ({totals['overlay_count']}) | init tables | "
        f"{totals['overlay_functions']} | {totals['overlay_instructions']} | "
        f"— | {totals['overlay_svcs']} |",
        "",
    ]

    for key in ("arm9", "arm7"):
        trace = payload[key]
        lines += [
            f"## {key.upper()} entry",
            "",
        ]
        if trace["functions"]:
            first = trace["functions"][0]
            lines += [
                f"Entry `0x{first['address']:08X}` in {first['mode'].upper()} mode, "
                f"{first['instructions']} instructions, terminated by `{first['termination']}`.",
                "",
                "```asm",
            ]
            lines += [f"0x{item['address']:08X}: {item['text']}" for item in first["sample"]]
            lines += ["```", ""]

        lines += [
            "### Functions",
            "",
            "| address | mode | insns | calls | SVCs | ended by | quality |",
            "|---|---|---|---|---|---|---|",
        ]
        for function in trace["functions"][:top]:
            lines.append(
                f"| `0x{function['address']:08X}` | {function['mode']} | "
                f"{function['instructions']} | {len(function['calls'])} | "
                f"{len(function['svcs'])} | {function['termination']} | "
                f"{function['quality']} |"
            )
        if len(trace["functions"]) > top:
            lines.append(
                f"| … | | | | | | {len(trace['functions']) - top} more in JSON |"
            )
        lines.append("")
        if trace["external_calls"]:
            lines.append("External targets:")
            lines.append("")
            for address, count in trace["external_calls"].items():
                lines.append(f"- `{address}` × {count}")
            lines.append("")
        if trace.get("unmapped_calls"):
            lines.append(
                f"Unmapped or data-like call targets: {trace['unmapped_calls']} "
                "(recorded, not followed)."
            )
            lines.append("")

    if payload["overlays"]:
        lines += [
            "## Overlays",
            "",
            "| id | RAM | size | bss | file | init ptrs | traced | insns | SVCs |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for overlay in payload["overlays"]:
            functions = overlay["functions"]
            instructions = sum(item["instructions"] for item in functions)
            svcs = sum(len(item["svcs"]) for item in functions)
            lines.append(
                f"| {overlay['id']:02d} | `0x{overlay['ram_address']:08X}` | "
                f"`0x{overlay['ram_size']:X}` | `0x{overlay['bss_size']:X}` | "
                f"{overlay['file_name']} | {len(overlay['seeds'])} | "
                f"{len(functions)} | {instructions} | {svcs} |"
            )
        lines.append("")

    svc_totals = Counter()
    for key in ("arm9", "arm7"):
        svc_totals.update(payload[key]["stats"]["svc_histogram"])
    if svc_totals:
        lines += [
            "## SVC sites",
            "",
            "| SVC | count |",
            "|---|---|",
        ]
        for number, count in svc_totals.most_common():
            lines.append(f"| `{number}` | {count} |")
        lines.append("")

    lines += [
        "## Notes",
        "",
        "- The walk follows direct `bl`/`blx` calls and forward tail branches.",
        "- Register-indirect calls and table jumps end the linear walk.",
        "- Overlay entry points come from each overlay's static-init table.",
        "- Traces are bounded by function and instruction limits; raise them with the CLI flags.",
        "",
    ]
    return "\n".join(lines)


def summarize(payload: dict, out_dir: Path) -> str:
    rom = payload["rom"]
    arm9 = payload["arm9"]["stats"]
    arm7 = payload["arm7"]["stats"]
    totals = payload["totals"]
    return "\n".join(
        [
            f"{rom['title']} ({rom['game_code']})",
            f"  ARM9  {arm9['functions']} functions / {arm9['instructions']} instructions / "
            f"{arm9['svcs']} SVC sites",
            f"  ARM7  {arm7['functions']} functions / {arm7['instructions']} instructions / "
            f"{arm7['svcs']} SVC sites",
            f"  overlays {totals['overlay_count']}: {totals['overlay_functions']} functions / "
            f"{totals['overlay_instructions']} instructions / {totals['overlay_svcs']} SVC sites",
            f"  wrote {out_dir}",
        ]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path, help="path to a .nds/.srl dump")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("work/boot-trace"),
        help="output directory (default: work/boot-trace)",
    )
    parser.add_argument(
        "--max-functions",
        type=int,
        default=DEFAULT_MAX_FUNCTIONS,
        help="function cap per main CPU",
    )
    parser.add_argument(
        "--max-instructions",
        type=int,
        default=DEFAULT_MAX_INSTRUCTIONS,
        help="instruction cap per function",
    )
    parser.add_argument(
        "--max-overlay-functions",
        type=int,
        default=DEFAULT_MAX_OVERLAY_FUNCTIONS,
        help="function cap per overlay",
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=DEFAULT_SAMPLES,
        help="entry instructions kept per function",
    )
    parser.add_argument(
        "--skip-overlays",
        action="store_true",
        help="do not walk overlay initializer tables",
    )
    parser.add_argument(
        "--json-only",
        action="store_true",
        help="write JSON without the Markdown report",
    )
    args = parser.parse_args(argv)

    if not HAVE_CAPSTONE:
        print(
            "boot_trace needs capstone. Install the dev requirements:\n"
            "  python -m pip install -r requirements-dev.txt",
            file=sys.stderr,
        )
        return 2

    if not args.rom.is_file():
        parser.error(f"file not found: {args.rom}")

    image = NdsImage(args.rom)
    payload = analyze(
        image,
        max_functions=args.max_functions,
        max_instructions=args.max_instructions,
        max_overlay_functions=args.max_overlay_functions,
        samples=args.samples,
        skip_overlays=args.skip_overlays,
    )

    args.out.mkdir(parents=True, exist_ok=True)
    slug = image.game_code.strip().lower() or "image"
    json_path = args.out / f"{slug}-boot-trace.json"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if not args.json_only:
        (args.out / f"{slug}-boot-trace.md").write_text(
            markdown(payload), encoding="utf-8"
        )

    print(summarize(payload, args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
