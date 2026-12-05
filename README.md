<p align="center">
  <img src="assets/readme/hero.svg" alt="Kirby Mass Attack Recompiled" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/STATUS-FIRST%20LEVEL-111111?style=for-the-badge" alt="Status: first level">
  <img src="https://img.shields.io/badge/TARGET-WINDOWS%20%7C%20MACOS%20%7C%20LINUX-111111?style=for-the-badge" alt="Windows, macOS and Linux">
  <img src="https://img.shields.io/badge/GAME-NINTENDO%20DS-111111?style=for-the-badge" alt="Nintendo DS">
</p>

<p align="center">
  <b>A native PC port of Kirby Mass Attack (Nintendo DS), built by static recompilation.</b><br>
  No emulator. The game's ARM9 and ARM7 code is translated ahead of time and runs on a small native runtime.
</p>

<p align="center">
  <img src="assets/readme/rule.svg" alt="" width="72%">
</p>

> [!IMPORTANT]
> **Private preview.** This repository contains no game code, ROMs, assets or keys. You need your own dumped copy of Kirby Mass Attack. The repository is private while the foundation is built; it will become public when there is a playable vertical slice.

## Status

<p align="center">
  <img src="assets/readme/progress.svg" alt="Port progress by milestone" width="100%">
</p>

Milestone percentages live in [`progress.json`](progress.json). The chart is regenerated from that file and the repository's git history on every push. The current state is **first level**: the pinned ndsrecomp backend boots the USA dump through the firmware path, plays the story intro, enters Green Grounds Stage 1, and accepts stylus input that spawns a star for Kirby to follow. Save persistence, audio and the remaining levels are not wired up yet.

## Activity

<p align="center">
  <img src="assets/readme/activity.svg" alt="Commit activity over the last twelve weeks" width="100%">
</p>

## The target

*Kirby Mass Attack* is the last Kirby game released for the Nintendo DS. It is a 2D, stylus-driven platformer built around controlling up to ten Kirbys at once.

| | USA | Europe |
|---|---|---|
| Title | `ATUMETEKIRBY` | `ATUMETEKIRBY` |
| Game code | `TADE` | `TADP` |
| Languages | En, Fr, Es | En, Fr, De, Es, It |
| Image | 128 MiB padded | 128 MiB padded |
| ARM9 binary | 0x53AA4 | 0x52924 |
| ARM7 binary | 0x237F0 | 0x237F0 |
| Overlays | 51 | 51 |
| Guest code | ~3.45 MB | ~3.45 MB |

Both dumps are complete and unencrypted. The USA release is the primary development target; Europe is used to keep the runtime region-clean and to validate the shared code path.

## Plan

| Stage | What "done" means |
|---|---|
| **Research** | Header, overlays, filesystem and NitroSDK surface are mapped; the boot path is traced in melonDS. |
| **Tooling** | Static boot tracer, ROM/FAT/overlay model, memory bus and load-plan checks are in place. |
| **Runtime** | ARM9 + ARM7 scheduling, memory map, IPC, IRQ, DMA and timers run a native shell. |
| **Boot** | ✅ Title, file select, story intro and Green Grounds Stage 1 render natively; touch advances and spawns a star. |
| **2D renderer** | Backgrounds, sprites, affine layers, windows, blending and palettes match the DS output closely enough for the first level. Stage 1 renders; parity audit is pending. |
| **Input** | Touch/stylus and buttons are mapped to mouse, keyboard and controller. |
| **Audio** | Music and effects play through the native audio path. |
| **Save** | The cartridge save device is detected and persisted in the user data folder. |
| **Main game** | All worlds, bosses, menus and story progression are playable. |
| **Minigames** | Every touch and timing minigame is playable. |
| **Release** | USA and Europe builds for Windows, macOS and Linux, with a launcher and save import. |

More detail is in [`docs/plan.md`](docs/plan.md).

## Repository layout

```text
.
├── assets/readme/        hero, rule and generated charts
├── bios/                 tracked README only; dumps are ignored
├── docs/                 plan, boot trace, bring-up notes
├── patches/ndsrecomp/    local MSVC/headless build patches
├── runtime/              native core: ROM, bus, load plan, backend notes
├── tests/                native and Python tests
├── third_party/          pinned ndsrecomp and recomp-ui submodules
├── tools/                ROM, boot trace, bank, runner and chart tools
├── requirements-dev.txt  capstone for the boot tracer
├── progress.json         milestone percentages
├── README.md
└── .github/workflows/    build matrix and progress chart refresh
```

## Tools

### Inspect a dump

The metadata inspector reads only the header, overlay table and file table; it does not extract or write game data.

```sh
python tools/inspect_nds.py "Kirby Mass Attack (USA).nds"
```

It prints the game code, ARM9/ARM7 sizes, overlay count and total guest code size.

### Static boot trace

`tools/boot_trace.py` disassembles the entry paths, follows direct calls and forward tail branches, resolves the ARM9 crt0's PC-literal handoff into Thumb main, records SVC sites and PC-relative literals, and walks every overlay's static-initializer table.

```sh
python -m pip install -r requirements-dev.txt
python tools/boot_trace.py "Kirby Mass Attack (USA).nds"
```

Reports are written to `work/boot-trace/` (ignored by Git) as Markdown and JSON. The tracer does not execute guest code and does not need a BIOS or firmware dump. More detail, including the current USA findings and limits, is in [`docs/boot-trace.md`](docs/boot-trace.md).

### Check local inputs

The retail boot path needs the two ARM9/ARM7 BIOS dumps, and the firmware-menu path needs a specific firmware revision. See [`bios/README.md`](bios/README.md) for the expected files and hashes.

```sh
python tools/verify_inputs.py --dir bios
```

### Native core

`kma_core` parses the ROM, maps the DS memory windows, loads the ARM9/ARM7 images, and builds the overlay load plan. `kma info` and `kma layout` run against a dump.

### Native backend

The pinned ndsrecomp backend is checked out as a submodule and driven by two scripts:

```sh
python tools/build_ndsrecomp.py "Kirby Mass Attack (USA).nds"
python tools/build_runner.py --toolchain "C:/path/to/llvm-mingw/bin"
```

`build_ndsrecomp.py` extracts the ARM9/ARM7 images, writes TOML configs with the boot-trace seeds, builds `nds_recompile`, and emits the title, BIOS and FreeBIOS banks. `build_runner.py` builds the runner with LLVM-MinGW (MSVC is not supported by the runner sources). The resulting runner boots to the title and file-select screens. Full commands, hashes and known gaps are in [`docs/bringup.md`](docs/bringup.md).

For the interactive SDL3 window:

```sh
python tools/fetch_sdl3.py
python tools/build_runner.py --toolchain "C:/path/to/llvm-mingw/bin" \
  --sdl3-prefix work/toolchains/SDL3-devel-3.4.10/SDL3-3.4.10
python tools/play.py
```

`play.py` reads the ROM path from the generated manifest, sets up the MinGW/SDL3 runtime paths, and launches the interactive player. Add `--freebios` for the generated-firmware direct path or `--save` to persist a save.

Add `--overlays` to `build_ndsrecomp.py` to emit overlay banks; overlay 0 alone is about 12 MB of generated C.

## Develop

Requires CMake 3.24+ and a C++20 compiler. The boot tracer and chart tooling use Python 3.12. The native backend additionally needs the pinned submodules and LLVM-MinGW:

```sh
git submodule update --init --recursive
```

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure

./build/runtime/kma info "Kirby Mass Attack (USA).nds"
./build/runtime/kma layout "Kirby Mass Attack (USA).nds"

python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python tools/boot_trace.py "Kirby Mass Attack (USA).nds"
```

With a multi-config generator, add `--config Release` to the build and `-C Release` to CTest. On Windows the executable is under `build/runtime/Release/`.

## Progress tracking

The charts are generated by [`tools/progress.py`](tools/progress.py):

* `progress.svg` is built from the milestone list in `progress.json`.
* `activity.svg` is built from the last twelve weeks of git history.
* The workflow in [`.github/workflows/progress.yml`](.github/workflows/progress.yml) runs on every push to `main`, regenerates both SVGs, and commits them when they change.

To update the milestone bars, edit `progress.json` and push. The next workflow run redraws the chart.

## Build

`kma_core` and its tests build on Windows, macOS and Linux. The native player path is Windows-first while ndsrecomp is pre-alpha: it builds with LLVM-MinGW, not MSVC, and boots to the title screen from generated banks. See [`docs/bringup.md`](docs/bringup.md) for the exact toolchain, commands and current gaps. No upstream code, generated banks, ROM data, BIOS or firmware is committed.

## Legal

This is an unofficial fan project. It is not affiliated with or endorsed by Nintendo, HAL Laboratory or ENGINES. Kirby and Nintendo DS are trademarks of their respective owners.

No ROMs, game code, assets, keys, BIOS dumps, firmware images or save files are included. You must own and dump your own copy of the game and your own BIOS/firmware. Do not commit or share extracted game data.

## License

The original code in this repository is released under the [MIT License](LICENSE).
