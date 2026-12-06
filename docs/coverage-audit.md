# Coverage bank audit

Status: **the hot runtime code is materialized offline. Compressed overlays are
decoded from the ROM, and every overlay is seeded from bundled address-only
entry points. Captured pages are diagnostic-only and are not compiled into a
player's build.**

## Method

Sources:

- installed merge: `~/Games/Kirby Mass Attack/coverage-ingest` (5 manifests,
  268 page versions, 249 not verbatim ROM, 91 captured banks written);
- `interpreted-ranges.json` execution counts;
- raw coverage manifests (`pages.entries[].executions`);
- static ARM9/ARM7 images, all 51 overlays, the offline ARM9 boot block, and the
  two ARM7 runtime aliases;
- 64-byte probes of every captured page against every ROM module/overlay at
  every offset;
- live memory reads and `tier3_coverage` from the runner during the heavy
  cinematic.

The full build passes the static overlay banks into the captured-bank dedup, so
the audit does the same.

## Result

### 1. Compressed overlays (materialized offline)

The overlay table's last word is a game-specific field: bit 24 means
"compressed", and the low 24 bits are the overlay file length/descriptor
offset. Two overlays use it:

| Overlay | Table word | Decoded range | Size |
|---|---|---:|---:|
| 27 | `0x0100FE44` | `0x022B5E4F..0x022CC020` | 90,577 |
| 28 | `0x01001F74` | `0x022B6F7E..0x022B7E40` | 3,778 |

The loader expands them in place with the **same backward-LZ routine** as the
ARM9 boot block (`0x02000950`, caller `0x0204485E` in the decoded boot block).
The 8/9-byte descriptor is at the end of the overlay file; `w1 >> 24` is the
header length (9 here), `w1 & 0xFFFFFF` is the source span, and `w2` is the
distance to the output end.

Decoding overlay 27 reproduces these captured generations **byte-for-byte**:

```
kma_cap_arm9_022b6000_f959c267
kma_cap_arm9_022b7000_2abf1819
kma_cap_arm9_022b8000_6f9a6e1b
kma_cap_arm9_022b9000_e114d6b4
kma_cap_arm9_022c6000_07c2a6c8
```

`tools/build_ndsrecomp.py` emits `kma_arm9_ov27_dec` / `kma_arm9_ov28_dec` from
the decoded ROM bytes and skips the raw compressed overlay banks. No game bytes
are stored in the seed module.

### 2. Overlays share one load base

Every ARM9 overlay is loaded at the same slot address (`0x022B5E20` for this
game). A captured page at `0x022B6000` therefore belongs to whichever overlay
was resident at that moment. Byte comparison is the only reliable attribution.

### 3. The 33 "remaining" captures are overlay 26

The earlier audit called the 33 captures at `0x022B5000`/`0x022B6000`/
`0x022B7000` "one-shot data" because their raw-manifest `executions` counts were
1-131. That reading was wrong: the count is per **page generation**. A module
loaded once and executed millions of times shows `executions=1`.

Two live probes settle it:

- The 33-40 FPS cinematic window from the user's performance logs is dominated
  by `0x022B6CD6`, `0x022B6CD8`, `0x022B6CDE`, `0x022B6CE2` (caller
  `0x020277DB`) with 22M fallthrough dispatches.
- Reading live bytes at `0x022B6CD6` during that window and searching every ROM
  module finds an exact match in **overlay 26** at offset `0xEB6`
  (`0x022B5E20 + 0xEB6`). Overlay 27 does not match there.

The static `kma_arm9_ov26` bank only had **1 function** because `overlay_spec()`
seeded it from the overlay's two init pointers alone. Overlay 26's functions are
called indirectly from the boot block/main code, so they were never discovered.

### 4. Address-only overlay seed bundle

`tools/gen_overlay_seeds.py` runs the build's own captured-page SHA
qualification (`merge_span_seeds` + `merge_generation_seeds`) once against the
coverage corpus and writes only the resulting addresses/modes to
`tools/kirby_overlay_seeds.py`. The bytes are still read from the player's ROM.

A candidate seed is kept only when its captured page is byte-identical to the
overlay's page (or when the span's page is a known captured page for that
overlay). This is what makes a shared load base safe.

| Overlay | Seeds | Functions after discovery |
|---|---:|---:|
| 26 (static) | 1,201 | 1,657 |
| 27 (decoded) | 3,066 | 5,376 |
| 28 (decoded) | 469 | 671 |

The hot row is now present again:

```c
{0x022B6CD6u, 1u, kma_arm9_ov26_tfunc_022B6CCE,
 &g_validation_kma_arm9_ov26__638},
```

That is the same function entry the installed build used, so the cinematic is
native without a coverage playthrough.

### 5. Verification

Fresh-install-style build (`--no-captured-banks --overlays`, 56 banks, zero
captured banks):

| Bank | Seeds | Functions |
|---|---:|---:|
| `kma_arm9_ov26` | 1,201 | 1,657 |
| `kma_arm9_ov27_dec` | 3,066 | 5,376 |
| `kma_arm9_ov28_dec` | 469 | 671 |

The full smoke route passes all functional gates. `tier3_entries9` is
**1,011,705**, down from **29,411,340** (96.6%). The remaining interpretation is
spread over BIOS/low-main-RAM code, not the overlay-26 cinematic:

```
title          52k
story intro    39k
stage select  197k
tutorial      278k
level         256k
star          180k
```

The scripted route's title-attract, story-idle, and stage-select-idle screens
all run at 700-2000+ unthrottled FPS on both builds (0.02-0.4 ms `exec_arm9`),
so the exact 33-40 FPS cinematic needs a specific interactive path; its hot
lane is now native and coalesced.

### 6. Static duplicates and invalid pages

- Captures that are byte-identical to a fixed bank are still skipped: the fixed
  bank now actually owns their functions.
- 1 capture was outside the ARM9 executable map (`0x01FF8000`, 168k interpreted
  entries, no valid region).
- `_capture_seeds_are_static` still catches pages that straddle an overlay
  boundary.

## Build changes

- `compressed_overlay_specs()` decodes table-flagged overlays offline.
- Static overlays merge bundled address-only seeds in `overlay_spec()`.
- `--no-captured-banks` is passed by the launcher; captured pages are
  diagnostic-only. The coverage workflow no longer runs in the player path.
- The launcher no longer ingests coverage or shows `REBUILD FOR NEW COVERAGE`.
- The codegen-only rebuild guard means UI-only updates do not force a rebuild.

Coverage remains available for development with `--coverage-dir` (and omitting
`--no-captured-banks`), but it is not part of a fresh install.
