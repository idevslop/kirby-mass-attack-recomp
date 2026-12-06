# Coverage bank audit

Status: **the hot runtime code is now materialized offline from compressed
overlays. The remaining captured pages are one-shot data (1–131 executions) and
are no longer compiled into a player's build.**

## Method

Sources:

- installed merge: `~/Games/Kirby Mass Attack/coverage-ingest` (5 manifests,
  268 page versions, 249 not verbatim ROM, 91 captured banks written);
- `interpreted-ranges.json` execution counts;
- raw coverage manifests (`pages.entries[].executions`);
- static ARM9/ARM7 images, all 51 overlays, the offline ARM9 boot block, and the
  two ARM7 runtime aliases;
- 64-byte probes of every captured page against every ROM module/overlay at
  every offset.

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

`tools/build_ndsrecomp.py` now emits `kma_arm9_ov27_dec` / `kma_arm9_ov28_dec`
from the decoded ROM bytes and skips the raw compressed overlay banks. Overlay
27 gets 2,288 **address-only** seeds from `tools/kirby_overlay_seeds.py`; the
decoded bank discovers **4,548 functions** (137 ARM, 4,411 Thumb). No game bytes
are stored in the seed module.

### 2. Static duplicates and invalid pages

- 13 captures were exact overlay duplicates once the build's overlay banks were
  included in the dedup (overlay 0, overlays 26/34/37, one 0x022B7000 page).
- 1 capture was outside the ARM9 executable map (`0x01FF8000`, 168k interpreted
  entries, no valid region).
- A seed-level static check (`_capture_seeds_are_static`) catches pages that
  straddle an overlay boundary: every observed entry point is already covered
  by static bytes.

### 3. The remaining 33 captures

After the decoded overlays and static filters, 33 pages remain at
`0x022B5000`, `0x022B6000`, and `0x022B7000`. Their raw-manifest execution
counts are:

```
max executions: 131, almost all 1 or 2
observed seeds:  1..28
best static overlay match: 7.8%..57.5%
```

They are **one-shot pages**: a bad branch, transient data, or a patched page
that the interpreter entered once or twice. They are not the hot code. The hot
spans in that region (8.3M entries at `0x022B6BFE`, etc.) belong to overlay 27,
which is now compiled from the ROM.

## Build changes

- `compressed_overlay_specs()` decodes table-flagged overlays offline.
- `--no-captured-banks` is passed by the launcher; captured pages are
  diagnostic-only. The coverage workflow no longer runs in the player path.
- The launcher no longer ingests coverage or shows `REBUILD FOR NEW COVERAGE`.
- The codegen-only rebuild guard means UI-only updates do not force a rebuild.

Coverage remains available for development with `--coverage-dir` (and omitting
`--no-captured-banks`), but it is not part of a fresh install.
