# Runtime code materialization

Status: **boot block, compressed overlays, and static-overlay seeds materialized
offline; coverage is diagnostic-only in the player build.**

Kirby Mass Attack does not execute only cartridge bytes. Its ARM9 boot loader
expands a compressed block in place, overwriting most of the cartridge ARM9
image and extending past it. The expanded block contains code that previously
existed only at runtime, so the build used to depend on a low-speed coverage
playthrough to capture it.

The boot block is now decoded deterministically from the player's own ROM at
build time. No game bytes are shipped.

## Format

The descriptor is the 8 bytes immediately before the destination start `P`:

```
u32 w1 = (header_len << 24) | (P - src_start)
u32 w2 = destination_end - P
```

The stream lives at `[src_start, P - header_len)`. It is read backwards, and
the output fills `[src_start, P + w2)` backwards (in place):

```
src = src_end
dest = P + w2
while src > src_start:
    flags = *--src              # 8 tokens, MSB first
    for bit in flags:
        if bit == 0:
            *--dest = *--src    # literal
        else:
            b1 = *--src
            b2 = *--src
            length   = (b1 >> 4) + 3
            distance = (((b1 & 0x0F) << 8) | b2) + 3
            repeat length:
                *--dest = dest[distance]   # overlapping copy
```

`w2` is **not** the output size. The output size is
`(P + w2) - src_start`.

The reader is the ARM routine at `0x02000950`. `tools/nds_lz.py` is a
validated Python implementation.

## Validation

For the USA dump (`TADE`,
`90052239cb1598da0a44ce70d516fb82bd1a83d5`) the boot block decodes to:

```
span   0x02004021 .. 0x0206E238
size   0x6A217 (434,711 bytes)
```

The earlier runtime capture at `0x02037000 .. 0x02056000` matches the offline
decode **byte-for-byte**:

```
126,976 / 126,976 bytes
```

The live runner (at 200k ARM9 cycles) also matches the decoder's output.

## Usage

```
python tools/materialize_boot.py "Kirby Mass Attack.nds"
python tools/materialize_boot.py rom.nds --out work/materialize/boot.bin
```

`tests/test_nds_lz.py` covers the format with synthetic literal and
back-reference streams; it does not need a ROM.

## Build integration

`tools/build_ndsrecomp.py` now calls `boot_block_spec()` on every build:

- decode the ARM9 block with `tools/nds_lz.py`;
- build the `0x02004000..0x02056000` bank from `0x02004021` onward;
- seed it from `tools/kirby_boot_seeds.py`, which stores **addresses and modes
  only** (16,516 entries, no game bytes);
- skip any captured bank that is fully contained in the same range.

A `--no-coverage` build produces:

```
kma_arm9_boot  size=0x52000  sha1=83a9d73d...  functions=27698
```

That is byte-identical to the previously proven captured bank, so a fresh
install no longer needs a coverage playthrough for the boot block.

### Compressed overlays

The overlay table's last word is a game-specific field: bit 24 means
"compressed", the low 24 bits are the overlay file length/descriptor offset.
Two overlays use it. Their files end with the same backward-LZ descriptor as the
boot block (header length 9 here), and the loader expands them in place:

```
ov27  output=[0x022B5E4F,0x022CC020)  90,577 bytes
ov28  output=[0x022B6F7E,0x022B7E40)   3,778 bytes
```

`compressed_overlay_specs()` decodes them with `nds_lz.py`; overlay 27
reproduces five captured pages exactly. Two address-only bundles seed the
static side:

- `tools/kirby_overlay_seeds.py` carries per-overlay entry points. When
  overlays share the `0x022B5E20` base, the generator attributes each observed
  PC by matching the captured page bytes to the overlay image, so a PC like
  `0x022B647C` goes to overlay 26, not whichever overlay happens to be first.
- `tools/kirby_main_seeds.py` carries observed entry points for the low
  `0x02000000` cartridge stub that runs before the decoded boot block.

Both contain addresses/modes only; the bytes still come from the player's ROM.
A fresh-install build now has **56 banks and zero captured banks**.

Coverage captures are diagnostic-only: the launcher passes
`--no-captured-banks`. The earlier "33 one-shot pages" were actually overlay 26:
captured-page `executions` is per generation, so a module loaded once and
executed millions of times reads as `1`. Live bytes at the hot cinematic loop
(`0x022B6CD6`) match overlay 26, and the bundled seeds restore its full bank.
The `REBUILD FOR NEW COVERAGE` path is gone.

The Windows titlebar icon is set from the multi-size `MassAttackLauncher.ico`
instead of scaling the 96 px logo into a 16 px titlebar.

## Performance finding

The 40 FPS cutscene is **native execution cost, not missing coverage**:
`tier3_arm9` is ~0.1 ms while `exec_arm9` is ~21 ms. 22M of 29M dispatches are
fall-throughs, and the hot loop lives in overlay 26 (`0x022B6CD6`).

The recompiler supports `--coalesce-fallthroughs`, which requires
`--validate-live-bytes`. `tools/build_ndsrecomp.py` now passes it. On the boot
bank alone it removes 23,021 fall-through dispatches, replacing them with
direct `goto`s.

A deterministic boot benchmark (285M ARM9 cycles, same ROM/config) gives:

```
old 2.000 s  dispatch_total=69,006,751  literal_fallthrough=51,637,132
new 1.614 s  dispatch_total=17,694,470  literal_fallthrough=   324,851
```

That is 1.24x on the whole boot workload and **99.4% fewer fall-through
dispatches**.

The user's last interactive performance log is the relevant baseline:

```
FPS min 33.5, avg 47.0, max 59.9
slow frames: exec_arm9 18.2..23.6 ms, literal_fallthrough 22.6M..28.8M
```

Those slow frames are exactly the fallthrough-dominated frames that
coalescing removes. The hot loop is overlay 26 at `0x022B6CD6`; the bundled
seeds restore its bank (1,775 functions) and the emitted bank has coalesced
fall-through edges. The fresh-install smoke route now passes with
`tier3_entries9=517,458` (down from 29,411,340); ~509,700 of that is the
game's runtime ITCM IRQ handler, leaving ~23k of game-code interpretation at the
shared overlay base. On Windows the launcher ships a TCC/Python shard compiler
that caches those runtime pages after the first session; a warm cache measures
**9,217**. Linux and macOS keep the interpreter fallback. If the cutscene misses
60 FPS, the next levers are `--flat-execution` (experimental), `-O3`, and LTO.
