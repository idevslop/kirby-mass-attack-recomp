# Native bring-up

Status: **the title screen and file-select screen render natively**, and a
synthetic touch advances the title. This is the first end-to-end run of the
pinned ndsrecomp backend with Kirby banks generated from the USA dump.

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

- `work/ndsrecomp/generated/title/kma_arm9_main*` — 570 functions
  (54 ARM, 516 Thumb).
- `work/ndsrecomp/generated/title/kma_arm7_main*` — 1,527 functions.
- `work/ndsrecomp/generated/banks/` — retail BIOS and FreeBIOS banks.

Add `--overlays` to emit overlay banks. Overlay 0 alone adds roughly 12 MB of
generated C, so it is opt-in.

## Build the runner

```sh
python tools/build_runner.py --work work/ndsrecomp \
  --toolchain "C:/path/to/llvm-mingw/bin"
```

The default is a headless runner (`NDS_SDL_BACKEND=NONE`). It configures the
pinned runner with `NDS_BOOTSTRAP_FIRMWARE=ON`, the generated title and platform
bank directories, and the ROM SHA-1. `--sdl3-prefix` switches to an SDL3 build
when a MinGW SDL3 development prefix is available.

## Run to the title

The local `work/ndsrecomp/game.toml` selects automatic startup and an 8 KiB
EEPROM save. A headless direct run:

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

At 600 vblanks the top screen shows the Kirby Mass Attack logo and the bottom
screen shows `Touch to Start`. A touch at `(128, 96)` advances to the
three-slot `Select File` screen. Screenshots stay under `work/` and are not
committed.

`--freebios --generated-firmware --boot direct` also executes the title path,
but the firmware-menu path is the one used for the capture.

## Known gaps

- The firmware image is not the verified `ae22de59...` dump. Replace it with
  the exact dump for the fully verified boot path.
- Selecting a save slot and starting a new game is the next input test.
- Overlay coverage is partial: only overlay 0 was generated for the touch run.
  The runner falls back to the Tier-3 interpreter for unbanked copied code.
- Audio was not checked. GPU2D rendering is live (title and file select).
- The runner is headless on this machine. SDL3 presentation is not wired up yet.
