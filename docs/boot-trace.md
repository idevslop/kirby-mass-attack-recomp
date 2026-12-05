# Boot trace

`tools/boot_trace.py` is a static tracer. It does not execute guest code, so it
cannot observe branches that depend on register values, memory, or overlay
loading order. What it can do is map the code that is reachable from the fixed
entry points and from every overlay's static-initializer table.

## What it walks

- ARM9 entry at the header's `arm9_entry`, initially in ARM mode.
- ARM7 entry at the header's `arm7_entry`, initially in ARM mode.
- Every overlay's `init_start..init_end` function-pointer array.
- Direct `bl`/`blx` calls and forward unconditional tail branches.
- ARM/Thumb mode switches from `blx` and from the ARM9 crt0 handoff pattern:
  a PC-relative `ldr` into a register followed by `bx` that register.

It records, per function: start, end, mode, instruction count, calls, tail
targets, SVC sites, PC-relative literals, and a short entry sample. It also
classifies literals as ARM9, ARM7, main RAM, shared WRAM, ARM7 WRAM, I/O, VRAM,
palette, OAM, BIOS, or plain values.

## Current USA result

The current USA dump produces this shape:

| image | functions | instructions | SVC sites |
|---|---|---|---|
| ARM9 | 33 | 1,946 | 2 |
| ARM7 | 5 | 117 | 0 |
| 51 overlay init tables | 147 | 2,216 | 0 |

The ARM9 crt0 starts at `0x02000800`, builds its stacks, clears regions, calls
`0x02000A78`, and hands off through a PC-relative literal to Thumb code at
`0x02000BC4`. The tracer follows that handoff and the first wave of calls from
Thumb main. Two SVC sites are recorded in function `0x02049B70` (SVC `0x0A` and
`0x0B`).

All 51 overlays are uncompressed and every overlay has an init table. Overlay 0
has the largest table (33 pointers) and traces to 46 functions; several
overlays have no init pointers at all, so only their load range is known.

## Limits

- Register-indirect calls and jump tables end the linear walk.
- Forward `b` targets are followed as tail calls; backward targets are treated
  as loops and are not re-queued.
- A call target that decodes as data is still recorded, but marked `short` or
  `unterminated` in the JSON. On the current dump, most of these are calls into
  a code region that is not plain Thumb at rest.
- Compressed overlays are not decoded. The current dump has none, but the tool
  reports the flag instead of guessing.
- Function and instruction caps bound the run; raise them with
  `--max-functions`, `--max-instructions` and `--max-overlay-functions`.

## Output

```sh
python tools/boot_trace.py "Kirby Mass Attack (USA).nds"
```

Writes `work/boot-trace/tade-boot-trace.md` and `.json`. `work/` is ignored by
Git. The Markdown report contains the ARM9/ARM7 entry disassembly, function
tables, external targets, the overlay table and the SVC histogram. The JSON
keeps the full per-function data, including literals and entry samples.

## Next

The tracer got us the static boot map. The ndsrecomp backend now boots the USA
dump through the title, file select, story intro and Green Grounds Stage 1; see
[`bringup.md`](bringup.md). The remaining work is save persistence, audio,
overlay coverage and the melonDS differential oracle.
