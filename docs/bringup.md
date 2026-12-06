# Native bring-up

Status: **the first level is playable**. The pinned ndsrecomp backend boots the
USA dump through the real firmware path, reaches the title and file-select
screens, plays the story intro, enters Green Grounds Stage 1, and accepts
stylus input that spawns a star for Kirby to follow.

This is the first end-to-end run of the backend with Kirby banks generated from
the USA dump.

## Inputs

- USA dump: `TADE`, SHA-1 `90052239cb1598da0a44ce70d516fb82bd1a83d5`.
- ARM9 BIOS and ARM7 BIOS: the two hashes in [`bios/README.md`](../bios/README.md).
- Firmware: a 256 KiB dump. The local bring-up uses a `MACg` image through
  `--firmware-path`, which the runner accepts as an explicit image. It is not
  the hash-verified `ae22de59...` image, so this is not the verified path yet.

## Toolchain

- ndsrecomp `v0.6.11`, commit `179ac63d9e4055e1218d61b3fd03c34a94880a6e`
  (`third_party/ndsrecomp`).
- recomp-ui `a95615751b413e043983944441ed8912066c65ce`
  (`third_party/recomp-ui`).
- LLVM-MinGW targeting `x86_64-w64-windows-gnu`; the runner does not build with
  MSVC. Clang 23.1.2 was used locally.
- CMake and Ninja.

Two local patches are applied by the build scripts:

- `patches/ndsrecomp/0001-arm-core-msvc-popcount.patch` lets `nds_recompile`
  build with MSVC on Windows.
- `patches/ndsrecomp/0002-runner-include-arm9-native.patch` fixes an
  unconditional debug-command reference in the headless runner.

## Generate banks

```sh
python tools/build_ndsrecomp.py "Kirby Mass Attack (USA).nds"
```

This extracts the ARM9/ARM7 images, writes configs with the image SHA-1 and
static-trace seeds, builds `nds_recompile`, and emits:

- `work/ndsrecomp/generated/title/kma_arm9_main*` — the ARM9 main image bank.
- `work/ndsrecomp/generated/title/kma_arm7_main*` — the ARM7 image bank at the
  cartridge header address.
- `work/ndsrecomp/generated/banks/` — retail BIOS and FreeBIOS banks.

Add `--overlays` to emit overlay banks. Overlay 0 alone adds roughly 12 MB of
generated C, so it is opt-in.

### Coverage-guided banks

When the runner exits a play session cleanly it writes a Tier-3 manifest under
`work/ndsrecomp/state/`. Ingest all parts and rebuild in one step:

```sh
python tools/ingest_coverage.py --work work/ndsrecomp --rebuild
```

`--rebuild` reuses the toolchain/SDL paths recorded in `build-info.json` and
regenerates the banks before rebuilding the runner. To inspect the report first,
run the ingest alone and then rerun `build_ndsrecomp.py` and `build_runner.py`.
The build picks up `<work>/coverage-ingest` automatically:

- `rom_alias_findings` becomes extra `kma_arm7_runtime_*` banks. Kirby's ARM7
  module is relocated to WRAM at `0x037F7D1C` (and a small copy at
  `0x027D2914`); without these banks every sound-engine instruction was
  interpreted, which is the cutscene audio stutter.
- `interpreted-ranges.json` supplies one seed per interpreted span. The
  `--span-seed-limit` option (default 2000 per bank) keeps generated code
  bounded; `0` means all spans.
- Captured page SHA-1s are matched against each overlay's 4 KiB pages before
  applying generation-qualified seeds, because overlays 5-50 share one load
  base.
- `images/` supplies content-validated banks for pages the game patches in
  place after loading (mainly the ARM9 main image). A ROM-derived bank fails its
  live-byte guard on those pages, so without them the hottest code falls back
  to the interpreter. The dispatcher selects whichever bank's guard matches
  live memory; overlapping ranges are expected. Captured overlay pages are
  included by default.

`--no-coverage` disables the whole pass; `--no-captured-banks` skips the
runtime-patched pages and `--no-captured-overlays` keeps the build smaller.

A fresh packaged install builds from the player's ROM before any coverage
manifest exists. For the verified USA dump, `build_ndsrecomp.py` therefore
falls back to the address-only runtime-alias seed set in
`tools/kirby_runtime_seeds.py`. That emits the two ARM7 WRAM banks on the first
launch, so the cutscene sound engine runs natively instead of through the
interpreter. Coverage still adds the ARM9 hot spans and runtime-patched page
banks. The launcher ingests `<work>/state/*-coverage-*.json` automatically on
the next rebuild, so after a player has visited a scene once, pressing REBUILD
turns the captured pages into validated banks. The first visit to a
runtime-patched scene still has to capture that coverage; shipping the captured
page bytes would mean shipping game code.

The full generated title directory is about 520 MB of C and the runner is about
200 MB. On the Stage-1 smoke path the coverage pass reduced interpreted ARM9
time from about 194 s to 80 s, and the captured runtime banks then reduced
interpreted ARM9 instructions by a further ~99.6%.

### ROM-only build

For distribution where users supply only the ROM, generate the runner's two
BIOS linker banks from the bundled FreeBIOS images:

```sh
python tools/build_ndsrecomp.py "Kirby Mass Attack (USA).nds" --rom-only \
  --work work/ndsrecomp-rom
python tools/build_runner.py --work work/ndsrecomp-rom \
  --toolchain "C:/path/to/llvm-mingw/bin" \
  --sdl3-prefix work/toolchains/SDL3-devel-3.4.10/SDL3-3.4.10
python tools/play.py --work work/ndsrecomp-rom
```

The manifest records `rom_only`, so `play.py` automatically uses
`--freebios --generated-firmware --boot direct`. The full smoke test passes on
this path; no retail BIOS or firmware dump is read.

## Build the runner

```sh
python tools/build_runner.py --work work/ndsrecomp \
  --toolchain "C:/path/to/llvm-mingw/bin"
```

The default is a headless runner (`NDS_SDL_BACKEND=NONE`). It configures the
pinned runner with `NDS_BOOTSTRAP_FIRMWARE=ON`, the generated title and platform
bank directories, and the ROM SHA-1. `--sdl3-prefix` switches to an SDL3 build
when a MinGW SDL3 development prefix is available.

### SDL3 presentation

Fetch the pinned MinGW SDL3 package and rebuild the runner with it:

```sh
python tools/fetch_sdl3.py
python tools/build_runner.py --work work/ndsrecomp \
  --toolchain "C:/path/to/llvm-mingw/bin" \
  --sdl3-prefix work/toolchains/SDL3-devel-3.4.10/SDL3-3.4.10
```

`build_runner.py` copies `SDL3.dll`, `libc++.dll` and `libunwind.dll` next to
`nds_runner.exe` and writes `work/ndsrecomp/build-info.json`. `play.py` reads
that file for the toolchain/SDL paths. Launch the interactive player with:

```sh
python tools/play.py
```

The local build reports `render driver: direct3d`, `audio driver: wasapi`, and
59.9 FPS at the title. Controls: arrows for the D-pad, `Z`=A, `X`=B, `S`=X,
`A`=Y, `Q`=L, `W`=R, `Enter`=Start, `Backspace`=Select; the mouse over the
bottom screen is the stylus; `Esc` opens settings. `play.py --freebios` uses
the FreeBIOS/generated-firmware direct path. Saves are enabled by default under
`work/ndsrecomp/state/`; pass `--no-save` for a clean run.

`play.py` puts the LLVM-MinGW bin directory on `PATH` so the runner can find
`libc++.dll` and `libunwind.dll`. If launching `nds_runner.exe` by hand, add
that directory and the SDL3 `x86_64-w64-mingw32/bin` directory to `PATH`.

If the window never appears, rerun `tools/build_runner.py`: it copies the MinGW
runtime DLLs next to the executable and refreshes `build-info.json`. `play.py`
reports `0xC0000135` specifically for a missing DLL.

### Smoke test

`tools/smoke_test.py` drives the headless debug server through the title, file
select, Story Mode intro, stage card, tutorial and star input. It checks that
each framebuffer transition happens and that the SPU emits non-silent samples:

```sh
python tools/smoke_test.py --toolchain "C:/path/to/llvm-mingw/bin"
```

Artifacts go to `work/smoke/`.

## Run to the title

The generated `work/ndsrecomp/game.toml` selects automatic startup and a
256 KiB flash save. A headless run:

```powershell
work\ndsrecomp\runner\nds_runner.exe bios 1000000000 `
  --rom "Kirby Mass Attack (USA).nds" `
  --boot firmware --firmware-path bios\firmware-MACg.bin `
  --config work\ndsrecomp\game.toml --no-save
```

For frame capture, run with `--serve --port 19842` and use the debug client in
`third_party/ndsrecomp/oracle/_client.py`:

```python
client.cmd("run_to_event", event="vblank9", count=600, stall=120000000)
w, h, rgb = client.framebuffer("B")
```

Screenshots stay under `work/` and are not committed.

## Input path

The bring-up was driven with the debug server's `touch` command. The path that
reaches gameplay is:

| step | input | result |
|---|---|---|
| 1 | `run_to_event` to vblank 600 | title screen |
| 2 | tap `(128, 96)` | `Select File` |
| 3 | tap `(40, 62)` | `Select Mode` for File 1 |
| 4 | tap `(150, 68)` | Story Mode intro |
| 5 | tap `(220, 178)` × ~40 | advance the story pages |
| 6 | hold `(35, 94)` | Green Grounds Stage 1 card |
| 7 | drag `(35, 100)` → `(34, 62)` then hold `(34, 62)` | enter the level |
| 8 | tap `(128, 96)` | dismiss the `Walking` tutorial overlay |
| 9 | hold/drag `(150, 100)` → `(198, 100)` | spawn a star; Kirby follows it |

The top screen carries the HUD (score, fruit, medals, Kirby count); the bottom
screen carries the level and the stylus target.

`--freebios --generated-firmware --boot direct` also executes the title path,
but the firmware-menu path is the one used for the capture.

## Known gaps

- The firmware image is not the hash-checked `ae22de59...` dump. That hash is
  classified by BizHawk as a known-hack firmware (`NDS_Firmware [b2].bin`). A
  clean NDS Lite firmware (`87dae250...`) boots through `--firmware-path`; the
  hard-coded check only applies to the default path.
- The cartridge save device is a 256 KiB flash. Creating a new file and
  relaunching with the same `--save-path` shows `LEVEL 1 / Green Grounds` on the
  file-select screen, so persistence works. Emulator save import/export and
  in-game save UI edge cases remain untested.
- Overlay coverage is complete: all 51 overlay banks are generated. The first
  level exercises a limited subset; later stages still need testing.
- Audio output is live and the SPU produces non-silent samples. Music and
  effects have not been listened to yet.
- Only `Green Grounds Stage 1` has been reached; later stages and bosses are
  untested.
