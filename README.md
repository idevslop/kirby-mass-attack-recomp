<p align="center">
  <img src="assets/readme/hero.png" alt="Kirby Mass Attack Recomp" width="100%">
</p>

<p align="center">
  <img src="assets/readme/rule.svg" alt="" width="72%">
</p>

[![Status](https://img.shields.io/badge/STATUS-PLAYABLE%2060%20FPS-111111?style=for-the-badge)](#status)
[![Platform](https://img.shields.io/badge/PLATFORM-WINDOWS%20%7C%20LINUX%20%7C%20MACOS-111111?style=for-the-badge)](#requirements)
[![License](https://img.shields.io/badge/LICENSE-MIT-111111?style=for-the-badge)](#license)

<p align="center">
  <a href="https://recomplauncher.com"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="48"></picture></a>
</p>

A native PC port of **Kirby Mass Attack** (Nintendo DS), built with [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp). The game's ARM9 and ARM7 code is statically recompiled and runs on a native runtime; no emulator is used at runtime.

The USA and Europe releases are supported from their own ROMs. The port boots through the retail firmware path or the bundled FreeBIOS direct path, reaches the title and file-select screens, plays the story intro, and runs the story, boss fights and sub-games at a stable 60 FPS. Touch controls, audio and 256 KiB flash saves are working. Europe builds use the same launcher and runner path; the Europe routes have not yet been exercised on this machine.

**How to play:** own the USA ROM (`TADE`) or Europe ROM (`TADP`). Install the release, or run
`python tools/launcher.py` from a checkout, pick the ROM when asked and press
Play. The first run builds the native game locally; later runs start directly.
Only the ROM is needed — no BIOS or firmware dump.

This repository contains no ROMs, BIOS/firmware dumps, generated game code, assets or keys. Builds use your own dumped copy of the game.

## Status

<p align="center">
  <img src="assets/readme/progress.svg" alt="Milestone progress" width="100%">
</p>

The chart is illustrative. The hashes, commands and build steps below are plain
text so they can be copied without retyping them from an image.

| Area | State |
|---|---|
| ROM / overlay model and boot tracer | Working |
| ndsrecomp ARM9 + ARM7 execution | Working |
| Boot → title → file select → story intro | Working |
| Story stages, bosses and minigames | Playable at a stable 60 FPS |
| Touch / stylus input | Working |
| SDL3 interactive frontend | Working |
| Save data | Working: 256 KiB flash, survives relaunch |
| Audio | Working; ARM7 sound engine runs natively |
| Full completion / medal sweep | Not exhaustively tested |
| Europe release | Build and launch path supported; not yet exercised |
| Linux x64 | Build path and CI release; not played locally |
| macOS x64 / arm64 | Build path and CI release; not played locally |
| Overlay banks | All 51 generated, plus captured runtime pages for the USA release |

## What works

- Native ARM9 and ARM7 execution through the pinned ndsrecomp backend.
- Title screen, file select, Story Mode and all five islands at a stable 60 FPS.
- Story stages, boss fights and sub-games running at 60 FPS in the tested routes.
- Stage loads, zone transitions and large fruit pickups without the earlier interpreter hitches.
- Dual-screen rendering with the top-screen HUD and bottom-screen level.
- Mouse/stylus input on the bottom screen, including the star that Kirby follows.
- SDL3 window with D3D presentation, keyboard input, SDL gamepad detection and a WASAPI audio device.
- Offline tooling for ROM inspection, static boot tracing, coverage ingestion and bank generation.

## Requirements

### Game data

| Input | Identity |
|---|---|
| Kirby Mass Attack (USA, `TADE`) | SHA-1 `90052239cb1598da0a44ce70d516fb82bd1a83d5` |
| Kirby Mass Attack (Europe, `TADP`) | SHA-1 `384923366aac7f0722663c12a5fdbd5a420833f1` |
| ARM9 BIOS | SHA-1 `bfaac75f101c135e32e2aaf541de6b1be4c8c62d` |
| ARM7 BIOS | SHA-1 `24f67bdea115a2c847c8813a262502ee1607b7df` |
| Firmware | SHA-1 `ae22de59fbf3f35ccfbeacaeba6fa87ac5e7b14b` (BizHawk known-hack b2; explicit path accepts any 256 KiB dump) |

Put the BIOS and firmware files under `bios/`; that directory is ignored by Git. They are only needed for the retail path. The `--rom-only` build uses the bundled FreeBIOS images and a generated firmware, so end users provide only the game dump. The current bring-up can also use a `MACg` firmware image via `--firmware-path`; that is a convenience path, not the hash-verified firmware image.

Copy-ready input identities:

```text
Kirby Mass Attack (USA)     90052239cb1598da0a44ce70d516fb82bd1a83d5
Kirby Mass Attack (Europe)  384923366aac7f0722663c12a5fdbd5a420833f1
biosnds9.rom                bfaac75f101c135e32e2aaf541de6b1be4c8c62d
biosnds7.rom             24f67bdea115a2c847c8813a262502ee1607b7df
firmware.bin             ae22de59fbf3f35ccfbeacaeba6fa87ac5e7b14b
```

### Build tools

- Windows x86-64, Linux x86-64, or macOS 13+ (x64 or arm64).
- Python 3.12.
- CMake 3.24+ and Ninja.
- Windows: [LLVM-MinGW](https://github.com/mstorsjo/llvm-mingw/releases) with its `bin` directory on `PATH`. The ndsrecomp runner does not build with MSVC.
- Linux: `clang++` or `g++`, plus the X11/Wayland/ALSA development packages used by SDL3.
- macOS: Xcode Command Line Tools (`clang++`), CMake and Ninja.
- SDL3 is fetched on Windows and built from source on Linux/macOS by `tools/fetch_sdl3.py`.

## Build

Clone with the pinned framework submodules:

```sh
git clone --recurse-submodules https://github.com/idevslop/kirby-mass-attack-recomp.git
cd kirby-mass-attack-recomp
git submodule update --init --recursive
```

Install the Python tooling:

```sh
python -m venv .venv
# Windows
.venv\Scripts\python -m pip install -r requirements-dev.txt
# Linux / macOS
.venv/bin/python -m pip install -r requirements-dev.txt
```

Verify your local inputs (only needed for the retail path):

```sh
python tools/verify_inputs.py --dir bios
```

### ROM-only build

For a launcher where users provide only their own `.nds` dump:

```sh
python tools/build_ndsrecomp.py "Kirby Mass Attack.nds" --rom-only ^
  --work work/ndsrecomp-rom
python tools/build_runner.py --work work/ndsrecomp-rom ^
  --toolchain "C:/path/to/llvm-mingw/bin" ^
  --sdl3-prefix work/toolchains/SDL3-devel-3.4.10/SDL3-3.4.10
python tools/play.py --work work/ndsrecomp-rom
```

`--rom-only` fills the runner's two BIOS linker slots from the bundled BSD
FreeBIOS images instead of retail dumps. The manifest marks the build as
ROM-only, so `play.py` automatically selects FreeBIOS + generated firmware and
does not ask for BIOS files. The full title-to-Stage-1 smoke test passes on
this path.

### Retail build

The default path uses your own ARM9/ARM7 BIOS dumps and a firmware image:

```sh
python tools/build_ndsrecomp.py "Kirby Mass Attack.nds"
```

Add `--overlays` to emit all 51 overlay banks (about 12 MB of generated C per large overlay; all 51 take a few minutes).

### Coverage-guided banks

The runner writes a Tier-3 coverage manifest to `work/ndsrecomp/state/` when a
play session exits cleanly. Ingest it and rebuild to compile the code that was
actually interpreted:

```sh
python tools/ingest_coverage.py --work work/ndsrecomp --rebuild
```

`--rebuild` ingests the session manifests, regenerates the banks and rebuilds the
runner using the toolchain/SDL paths already recorded in `build-info.json`. Run
the three steps manually if you want to inspect the ingest report first:

```sh
python tools/ingest_coverage.py --work work/ndsrecomp
python tools/build_ndsrecomp.py "Kirby Mass Attack.nds" --overlays
python tools/build_runner.py --toolchain "C:/path/to/llvm-mingw/bin" ^
  --sdl3-prefix work/toolchains/SDL3-devel-3.4.10/SDL3-3.4.10
```

`build_ndsrecomp.py` reads `<work>/coverage-ingest` automatically:

- **Runtime aliases.** The cartridge header names an ARM7 load address, but the
  game relocates the sound CPU into WRAM. A bank is emitted at each observed
  runtime base (`arm7_runtime_*`), so the audio engine runs natively instead of
  through the interpreter.
- **Interpreted spans.** The hottest `--span-seed-limit` span starts (default
  2000 per bank) are added as seeds. `--span-seed-limit 0` uses every span and
  produces a much larger build.
- **Captured runtime pages.** The main ARM9 image is patched in place before
  some code runs, so a bank compiled from the cartridge bytes fails its
  live-byte guard there. Captured pages are compiled as extra
  content-validated banks; the dispatcher picks whichever bank matches live
  memory. Overlay captures are included by default.
- **Overlay generations.** Captured page SHA-1s are matched against each
  overlay's bytes before its seeds are applied, so overlays that share a load
  base are not conflated.

Pass `--no-coverage` to ignore the ingest output, `--no-captured-banks` to skip
the runtime-patched pages, or `--no-captured-overlays` for a smaller build. On
the Stage-1 smoke path this pass reduced interpreted ARM9 time by about 59%,
then the captured runtime banks took interpreted ARM9 instructions down by
about 99.6% versus the pre-coverage build.

Build the SDL3 runner:

```sh
python tools/fetch_sdl3.py
python tools/build_runner.py --toolchain "C:/path/to/llvm-mingw/bin" ^
  --sdl3-prefix work/toolchains/SDL3-devel-3.4.10/SDL3-3.4.10
```

Launch it:

```sh
python tools/play.py
```

`play.py` reads the ROM path and bank layout from the generated manifest. It saves to `work/ndsrecomp/state/kirby.sav` by default; add `--no-save` for a clean run. Use `--freebios` for the FreeBIOS + generated-firmware direct-boot path.

`build_runner.py` copies `SDL3.dll`, `libc++.dll` and `libunwind.dll` next to the runner and records the toolchain/SDL paths in `work/ndsrecomp/build-info.json`, which `play.py` uses automatically. If the window never opens, rerun `build_runner.py`; `play.py` reports `0xC0000135` for a missing DLL.

### Launcher

`tools/launcher.py` wraps the whole flow in the same shape as the other PC
recomps: pick the ROM, build once, then play with display and stylus settings.
The window follows the same black, thin-ruled look as the other idevslop
launchers and uses the project mark in the title bar.

```sh
python tools/launcher.py
```

It stores settings in `work/launcher/launcher-settings.json` (or under
`RECOMPLAUNCHER_DATA` when the launcher starts the game) and builds into
`work/launcher/` by default. The command-line modes are what a launcher calls:

```sh
python tools/launcher.py --prepare --game "Kirby Mass Attack.nds"
python tools/launcher.py --play -- --screen-layout separate --window-scale 2
```

The launcher detects LLVM-MinGW, SDL3 and the recompiler automatically; the
desktop window has no compiler or SDL path fields. It searches the release's
`toolchain/` folder, the checkout's `work/toolchains` and `dist/*/toolchain`
folders, the last successful `build-info.json`, `PATH`, and common install
locations. A packaged release normally needs no setup beyond picking the ROM;
a locally built `dist/KirbyLauncher.exe` finds the checkout's toolchain and
SDL3 automatically too.

The in-game Esc menu uses the same black, thin-ruled design and exposes the
launcher's display and control settings: screen layout, window scale,
fullscreen, supersampling, texture upscaling, anti-aliasing, virtual stylus,
relative-mouse touch, pointer sensitivity and the keyboard/controller presets.
Most changes apply immediately (a layout change rebuilds the windows in place);
every accepted change is written back to `launcher-settings.json`, so the
launcher window shows the new values the next time it opens.

The game windows use the same name and project mark in their title bars:
"Kirby Mass Attack Recomp" for the stacked window, or "Top Screen"/"Bottom
Screen" variants when the screens are separate. The Esc-menu settings above
are shared by both layouts.

The window also has keyboard and controller layout presets, a capture-based
Remap Controls dialog for individual buttons and stick directions, save
backup/import, and writes `logs/launcher.log` beside the build
(`{data}/logs/launcher.log` under RecompLauncher). Remap opens Keyboard and
Controller tabs: keyboard rows wait for the next key, and controller rows
capture XInput buttons and sticks, with a control picker when no XInput pad is
connected. Rebinding a control already used elsewhere swaps the two. The
launcher writes the build state only after a successful build, so a cancelled
build is retried.

For the [RecompLauncher](https://recomplauncher.com) ecosystem, the repository
ships `recomplauncher.json`. It declares the USA and Europe ROM checks (`TADE`, `TADP`), the
`--prepare` build step, the `--play` start step, save locations and the display
and control settings. The standard launcher then provides Easy Setup, updates
and Big Picture mode without a custom UI.

Package the launcher with:

```sh
python -m pip install -r requirements-launcher.txt
python tools/build_launcher_exe.py
```

This produces `dist/KirbyLauncher.exe` on Windows and `dist/KirbyLauncher` on
Linux/macOS. One program does both sides: the `--prepare` build step prints
`progress ...` lines for RecompLauncher, and the no-argument desktop window
hides its console.

Windows portable release:

```sh
python tools/fetch_toolchain.py
python tools/package_release.py ^
  --toolchain "work/toolchain/llvm-mingw/bin" ^
  --sdl3-prefix "work/toolchains/SDL3-devel-3.4.10/SDL3-3.4.10" ^
  --zip
```

Linux/macOS portable release:

```sh
python tools/fetch_sdl3.py
# Linux
python tools/package_release.py --sdl3-prefix work/toolchains/SDL3-3.4.10 --tar
# macOS
python tools/package_release.py --sdl3-prefix work/toolchains/SDL3-3.4.10 --zip
```

Tagged releases (`v*`) use `.github/workflows/release.yml`, which builds the
recompiler and launcher on Windows, Ubuntu 22.04, and macOS (x64 and arm64),
packages each platform folder, and attaches the archives to the GitHub release.

The release contains `third_party/ndsrecomp`, `third_party/recomp-ui`,
`third_party/RecompAchievements`, the nested FreeBIOS images, SDL3, and a
prebuilt `tools/nds_recompile` (`nds_recompile.exe` on Windows). On Windows the
LLVM-MinGW toolchain is bundled. Linux/macOS releases bundle SDL3, CMake, Ninja
and the recompiler sources, and use the host `clang++`/`g++` for the first
build. The launcher finds everything next to itself, so the player only
supplies the ROM.

### Achievements

The runner includes a Recomp Achievements bridge. It connects to the local
RecompLauncher channel when `RL_SESSION` is set, exposes the Nintendo DS main
RAM and DTCM to rcheevos, reports the save load, and checks the hosted list
once per frame. Outside RecompLauncher every call is a no-op.

`achievements/kirby-mass-attack.json` is an original starter set of nine
achievements covering stage fruit, the current-stage medal byte, minigame
scores, and giant Kirby. `achievements/badges/` holds original monochrome
badges. The list is ready for the Recomp Achievements set editor but is not yet
published. It is currently USA-only because the Europe RAM layout has not been
mapped; Europe builds run without that list rather than risk false unlocks.
Story bosses, island completion, the 100% checklist sweep and the individual
minigame flags still need their save/RAM fields mapped; see
`achievements/README.md` for the exact addresses and the submission steps.
RetroAchievements trigger logic and badges are not copied.

### Verification

The headless smoke test drives the title → file select → Story Mode → Green
Grounds path, checks each framebuffer transition, exercises the star input,
confirms that the SPU produces non-silent samples, and fails if interpreted
ARM9 work regresses above a small ceiling:

```sh
python tools/smoke_test.py --toolchain "C:/path/to/llvm-mingw/bin"
```

Screenshots and a JSON result (including the live `tier3_entries9` count) are
written under `work/smoke/`.

### Controls

| Input | Action |
|---|---|
| Arrow keys | D-pad |
| `Z` / `X` | A / B |
| `S` / `A` | X / Y |
| `Q` / `W` | L / R |
| `Enter` | Start |
| `Backspace` | Select |
| Mouse over bottom screen | Stylus |
| `Esc` | Settings |

### Save files

The game writes a raw 256 KiB flash image to `work/ndsrecomp/state/kirby.sav`.
`tools/save_tool.py` moves it in and out without touching the running game:

```sh
python tools/save_tool.py info
python tools/save_tool.py export --out kirby-backup.sav
python tools/save_tool.py import --in kirby-backup.sav
python tools/save_tool.py backup
```

Imports accept raw 262144-byte `.sav` images and Action Replay Max `.duc`
files; the previous save is copied to a timestamped `.bak-*` file first.

## How it works

<p align="center">
  <img src="assets/readme/pipeline.svg" alt="Native build and runtime pipeline" width="100%">
</p>

1. `tools/build_ndsrecomp.py` extracts ARM9/ARM7 (and optional overlays), writes ndsrecomp TOML configs with image hashes and boot-trace seeds, builds `nds_recompile`, and emits C banks.
2. `tools/build_runner.py` builds the pinned ndsrecomp runner with the generated title banks, BIOS/FreeBIOS banks and the ROM SHA-1 gate.
3. The runner boots the cartridge through the firmware path. Recompiled banks execute the game; copied or unbanked code falls back to the Tier-3 interpreter.
4. `tools/play.py` sets up the MinGW/SDL3 runtime DLLs and opens the interactive window.

## Tools

| Tool | Purpose |
|---|---|
| `tools/inspect_nds.py` | Header, overlay and filesystem metadata |
| `tools/verify_inputs.py` | BIOS/firmware hash checks |
| `tools/boot_trace.py` | Static ARM9/ARM7 and overlay-init tracer |
| `tools/build_ndsrecomp.py` | Config generation, bank emission and recompiler build |
| `tools/ingest_coverage.py` | Ingest runner coverage manifests into build seeds |
| `tools/build_runner.py` | ndsrecomp runner build (headless or SDL3) |
| `tools/launcher.py` | Desktop launcher, ROM build and play modes |
| `tools/launcher_ui.py` | Themed Tkinter window for the desktop launcher |
| `tools/launcher_bindings.py` | NDS binding parsing, names and key mapping |
| `tools/launcher_remap.py` | Keyboard and XInput capture dialog |
| `tools/build_launcher_exe.py` | PyInstaller packaging for `KirbyLauncher.exe` |
| `tools/package_release.py` | Portable release folder with toolchain and sources |
| `tools/fetch_toolchain.py` | Pinned LLVM-MinGW download for release packaging |
| `tools/save_tool.py` | Inspect, export, import and back up the 256 KiB save |
| `tools/fetch_sdl3.py` | Pinned SDL3 MinGW package download |
| `tools/play.py` | Interactive SDL3 launcher |
| `tools/smoke_test.py` | Headless end-to-end screen/input/audio smoke test |
| `tools/nds_image.py` | Shared ROM/FAT/FNT/overlay reader |
| `tools/render_charts.py` | Renders the README milestone and pipeline SVGs |
| `tools/render_achievement_badges.py` | Renders the original achievement badges |

### README assets

`assets/readme/hero.png` and `rule.svg` are static. `progress.svg` and
`pipeline.svg` are rendered by `tools/render_charts.py` from `progress.json`.
There is no CI job that commits chart updates; run the script manually after
editing the milestone data. The header mark and README tile live in
`assets/branding/`, and the same mark supplies `assets/KirbyLauncher.ico` for
the packaged executable.

## Project layout

```text
.
├── achievements/         original Recomp Achievements list and badges
├── assets/branding/      project mark, app icon sizes and README tile
├── assets/readme/        hero PNG, rule, progress and pipeline SVGs
├── bios/                 local BIOS/firmware inputs (README only is tracked)
├── docs/                 plan, boot trace and bring-up notes
├── patches/ndsrecomp/    local build patches and achievement bridge
├── runtime/              native ROM model, memory bus, load plan, backend notes
├── tests/                native and Python tests
├── third_party/          pinned ndsrecomp, recomp-ui and achievement SDK submodules
├── tools/                ROM, trace, bank, runner, chart and launcher tools
├── CMakeLists.txt        native core build
├── progress.json         milestone data used by tools/render_charts.py
├── README.md
└── .github/workflows/    build and test matrix
```

## Known limitations

- The USA release has been exercised; the Europe build/launch path is implemented but has not been played through on this machine.
- Europe builds do not reuse the USA coverage-tuned captured banks because the ROM hash and code layout differ. They recompile from the Europe ROM; performance should be rechecked once Europe coverage is collected.
- Linux and macOS builds are produced and packaged by CI but have not been played through locally. Linux first-build requires `clang++`/`g++`, CMake and Ninja; macOS requires Xcode Command Line Tools, CMake and Ninja. SDL3, the recompiler, and the runner sources are bundled.
- The verified firmware path still needs the exact `ae22de59...` image. The local `MACg` image works through `--firmware-path` but is not hash-verified.
- The cartridge save is a 256 KiB flash device. Creating and reloading a save
  across launches works; raw `.sav`/`.duc` import/export works; conversion for
  individual emulator formats is not covered.
- Audio output is live and the SPU produces non-silent samples. The ARM7 sound
  engine now runs from a runtime-alias bank; the remaining mix still needs a
  formal listening pass.
- Overlay coverage is partial. The coverage-guided pass compiles the hottest
  interpreted spans and the captured runtime pages; a small remainder (mostly
  rarely executed overlay and ITCM pages) still falls back to the interpreter.
- The tested story, boss and minigame routes run at a stable 60 FPS. A full
  100% completion and medal sweep has not been done, and some stage-specific
  edge cases may still be untested.
- Fullscreen, control remapping and display scaling are exposed through the
  launcher but have not been exhaustively audited.
- Recomp Achievements has a validated nine-achievement starter set. Story,
  boss, 100% checklist and minigame completion triggers are still being mapped,
  and the list is not published yet.

## Next steps

1. **Finish the achievement set.** Map verified boss-defeat writes for Whispy
   Woods (`0111`), Lady Ivy (`0212`), King Dedede (`0312`), Skullord (`0412`)
   and Necrodeus (`0505`), then add the five boss achievements and original
   monochrome badges. The current set is nine USA-only achievements.
2. **Map Europe.** Locate the Europe equivalents of the USA stage/fruit/score
   and boss flags, then either publish a separate Europe list or add
   region-specific rules. Keep the list USA-only until each rule is verified.
3. **Complete the 100% sweep.** Identify the island-completion, medal,
   gold-star, checklist and individual minigame flags, and finish decoding the
   save layout so those achievements can be tested against a clean save.
4. **Harden the release.** Retry or replace the macOS arm64 CI runner, cut a
   tagged `v*` release so assets attach to a GitHub Release, and run one
   clean-machine packaged build/play pass on each platform.
5. **Run the parity audits.** Exercise every stage, boss and minigame for touch
   accuracy, audio, frame pacing and edge cases that the smoke route does not
   cover.

## Credits

- [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp) and [recomp-ui](https://github.com/RetroPortingToolKit/recomp-ui) for the static-recompilation runtime.
- [RecompAchievements](https://github.com/elripalda/RecompAchievements) for the achievement SDK and rcheevos integration.
- The melonDS team for the DS hardware models.
- [FreeBIOS](https://github.com/mstan/freebios) for the optional no-dump BIOS path.
- HAL Laboratory and Nintendo for the original game.

## Legal

This is an unofficial fan project. It is not affiliated with or endorsed by Nintendo, HAL Laboratory or any original developer. Kirby and Nintendo DS are trademarks of their respective owners.

No ROMs, game code, assets, keys, BIOS dumps, firmware images or save files are included. You must own and dump your own copy of the game and your own BIOS/firmware. Do not commit or share extracted game data.

## License

The original code in this repository is released under the [MIT License](LICENSE). The [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp) submodule keeps its own PolyForm Noncommercial/GPL terms; the MIT license here covers only original code.
