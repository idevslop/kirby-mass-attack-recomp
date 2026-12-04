# Execution backend

This directory is the planned boundary between `kma_core` and a static
recompilation backend. No backend is linked yet. The native tools build and
run without one.

## Current core

`kma_core` owns the parts that are independent of the CPU backend:

- `kma::Rom` — NDS header, ARM9/ARM7 images, FAT, overlay table.
- `kma::Bus` — DS RAM/VRAM/PAL/OAM windows, byte/half/word access, image loads.
- `kma::plan_layout` — static load map for both CPUs and every overlay.

These are tested on Windows, macOS and Linux in the `build` workflow.

## Target backend: ndsrecomp

The intended backend is [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp),
the ARM9/ARM7 static recompiler. It is pre-alpha and has no turnkey clean-clone
game build, so it is not vendored here yet. Integration will be pinned to a
specific commit and kept behind this boundary.

What the backend has to supply:

- ARM946E-S and ARM7TDMI execution over the shared memory map.
- Dual-CPU event scheduling, IPC FIFO/IPCSYNC, IRQ, DMA and timers.
- 2D engines, touch input, audio and the cart save device as host services.
- Recompiled banks generated from the player's own dump, never committed.

What it consumes from `kma_core`:

- The parsed `Rom` and its file/overlay reads.
- The `Bus` address space, so generated code and the interpreter see the same
  memory.
- The load plan, so overlay banks are registered at their real RAM addresses.

## Integration order

1. Pin an upstream commit and record its license/attribution requirements.
2. Generate ARM9, ARM7 and overlay banks from the USA dump.
3. Replace the `run` stub with a runner that maps `Bus` into the backend.
4. Bring up the crt0 handoff and the first frame before adding host services.
5. Add the melonDS oracle diff for memory and frame comparisons.

## Licensing

Upstream `ndsrecomp` uses the PolyForm Noncommercial License 1.0.0, with some
GPL-3.0-or-later runtime components. Any vendored or linked upstream code
keeps those terms. The MIT license in this repository covers only original
code. Resolve the combined-work and redistribution question before shipping a
public binary.
