#!/usr/bin/env python3
"""Build and launch Kirby Mass Attack Recomp from the player's own ROM.

Two command-line modes are what ``recomplauncher.json`` calls:

    KirbyLauncher.exe --prepare --game game.nds --work <data>/build
    KirbyLauncher.exe --play --work <data>/build --rom game.nds

Run it without arguments for the small desktop window: pick the ROM, build, and
play with the display/stylus settings saved beside the build.

The build path is intentionally the same as the repository tools:
``build_ndsrecomp.py --rom-only`` then ``build_runner.py``.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import sys
import threading
import zipfile
from datetime import datetime, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import build_ndsrecomp  # noqa: E402
import build_runner  # noqa: E402
import play  # noqa: E402
import save_tool  # noqa: E402

GAME_CODE = "TADE"
ROM_SHA1 = "90052239cb1598da0a44ce70d516fb82bd1a83d5"
# Bump this when what the launcher/build produces changes, so RecompLauncher
# rebuilds the game after a new release instead of reusing the old build.
LAUNCHER_VERSION = "0.2.0"
DEFAULT_WORK = ROOT / "work" / "launcher"
DEFAULT_SDL = ROOT / "work" / "toolchains" / "SDL3-devel-3.4.10" / "SDL3-3.4.10"

KEYBOARD_PRESETS = {
    "Default (arrows + Z/X/S/A/Q/W)": "",
    "WASD + J/K/U/I": "26,22,4,7,13,14,24,12,20,8,40,42",
}
PAD_PRESETS = {
    "D-pad + A/B/X/Y (default)": "",
    "Left stick + A/B/X/Y": "102,103,100,101,1,2,3,4,10,11,7,5",
    "Left stick, swap A/B": "102,103,100,101,2,1,3,4,10,11,7,5",
    "Left stick, swap A/B and X/Y": "102,103,100,101,2,1,4,3,10,11,7,5",
    "D-pad, swap A/B": "12,13,14,15,2,1,3,4,10,11,7,5",
    "D-pad, swap A/B and X/Y": "12,13,14,15,2,1,4,3,10,11,7,5",
}


def install_root() -> Path:
    """Release folder, or the repository when running from source."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return ROOT


def settings_file() -> Path:
    data = os.environ.get("RECOMPLAUNCHER_DATA")
    if data:
        return Path(data) / "launcher-settings.json"
    return DEFAULT_WORK / "launcher-settings.json"


def hide_console() -> None:
    """The packaged launcher is a console exe so prepare can print progress."""
    if os.name != "nt":
        return
    try:
        import ctypes

        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)
    except Exception:
        pass


_LOG_STREAM = None


def set_log(path: Path) -> None:
    global _LOG_STREAM
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        _LOG_STREAM = path.open("a", encoding="utf-8")
    except OSError:
        _LOG_STREAM = None


def emit(message: str) -> None:
    # A PyInstaller windowed exe has no stdout; the console builder does.
    if sys.stdout is not None:
        print(message, flush=True)
    if _LOG_STREAM is not None and not isinstance(sys.stdout, Tee):
        _LOG_STREAM.write(message + "\n")
        _LOG_STREAM.flush()


def emit_progress(fraction: float, message: str) -> None:
    """RecompLauncher reads `progress <0-1> <text>` lines as build progress."""
    emit(f"progress {max(0.0, min(1.0, fraction)):.3f} {message}")


def validate_rom(rom: Path) -> dict:
    if not rom.is_file():
        raise SystemExit(f"ROM not found: {rom}")
    data = rom.read_bytes()
    if len(data) < 0x200:
        raise SystemExit(f"{rom} is too small to be a Nintendo DS ROM")
    code = data[0x0C:0x10].decode("ascii", "replace")
    sha1 = hashlib.sha1(data).hexdigest()
    if code != GAME_CODE:
        raise SystemExit(
            f"{rom} is game code {code!r}; this build expects {GAME_CODE} "
            "(Kirby Mass Attack, USA)"
        )
    if sha1 != ROM_SHA1:
        emit(
            f"warning: ROM SHA-1 is {sha1}; the verified USA dump is {ROM_SHA1}. "
            "The build will use the file anyway."
        )
    return {"game_code": code, "sha1": sha1, "path": str(rom.resolve())}


def extract_zip_rom(source: Path, destination: Path) -> Path:
    """Extract the first .nds from a zip into the build folder."""
    try:
        with zipfile.ZipFile(source) as archive:
            names = [
                name
                for name in archive.namelist()
                if name.lower().endswith(".nds") and not name.endswith("/")
            ]
            if not names:
                raise SystemExit(f"{source} does not contain a .nds ROM")
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(names[0]) as reader, destination.open("wb") as writer:
                shutil.copyfileobj(reader, writer, length=1 << 20)
    except zipfile.BadZipFile:
        raise SystemExit(f"{source} is not a valid zip file")
    return destination


def find_toolchain(explicit: Path | None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(explicit)
    root = install_root()
    candidates += [
        root / "toolchain" / "llvm-mingw" / "bin",
        root / "toolchain" / "bin",
        ROOT / "work" / "toolchain" / "bin",
    ]
    env = os.environ.get("LLVM_MINGW_BIN")
    if env:
        candidates.append(Path(env))
    found = shutil.which("clang++.exe") or shutil.which("clang++")
    if found:
        candidates.append(Path(found).parent)
    for candidate in candidates:
        if (candidate / "clang++.exe").is_file() or (
            candidate / "clang++"
        ).is_file():
            return candidate.resolve()
    raise SystemExit(
        "LLVM-MinGW was not found. Put its bin folder at "
        f"{root / 'toolchain' / 'llvm-mingw' / 'bin'} or pass --toolchain."
    )


def find_sdl_prefix(explicit: Path | None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(explicit)
    root = install_root()
    candidates += [
        root / "toolchain" / "SDL3",
        root / "SDL3",
        DEFAULT_SDL,
    ]
    for candidate in candidates:
        if not candidate.exists():
            continue
        if any(candidate.rglob("SDL3Config.cmake")) or any(
            candidate.rglob("SDL3.dll")
        ):
            return candidate.resolve()
    raise SystemExit(
        "SDL3 development files were not found. Put them under "
        f"{root / 'toolchain' / 'SDL3'} or pass --sdl3-prefix."
    )


def find_recompiler(explicit: Path | None, work: Path) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(explicit)
    root = install_root()
    candidates += [
        root / "tools" / "nds_recompile.exe",
        work / "build" / "Release" / "nds_recompile.exe",
        work / "build" / "nds_recompile.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


def launcher_identity() -> str:
    """Fingerprint the launcher so a new release rebuilds the game."""
    paths: list[Path] = []
    if getattr(sys, "frozen", False):
        paths.append(Path(sys.executable))
    else:
        paths.append(Path(__file__))
        paths += [
            TOOLS / "build_ndsrecomp.py",
            TOOLS / "build_runner.py",
            TOOLS / "play.py",
            TOOLS / "save_tool.py",
        ]
    digest = hashlib.sha1()
    for path in paths:
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def build_state_path(work: Path) -> Path:
    return work / "build-state.json"


def load_build_state(work: Path) -> dict | None:
    path = build_state_path(work)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def build_is_current(state: dict | None, rom_sha1: str | None, work: Path) -> bool:
    if not state:
        return False
    if state.get("version") != LAUNCHER_VERSION:
        return False
    if state.get("launcher_sha1") != launcher_identity():
        return False
    if rom_sha1 and state.get("rom_sha1") != rom_sha1:
        return False
    if not (work / "manifest.json").is_file():
        return False
    if not (work / "input.nds").is_file():
        return False
    runner = work / "runner" / "nds_runner.exe"
    return runner.is_file()


def prepare(args: argparse.Namespace) -> int:
    work = (args.work or DEFAULT_WORK).resolve()
    work.mkdir(parents=True, exist_ok=True)
    copied_rom = work / "input.nds"
    state = load_build_state(work)
    source = (args.game or args.rom)
    if source is not None:
        source = source.resolve()

    info = None
    rom_sha1: str | None = None
    if source is not None and source.suffix.lower() == ".zip":
        emit_progress(0.01, "Extracting the ROM from the zip")
        source = extract_zip_rom(source, copied_rom)
    if source is not None:
        info = validate_rom(source)
        rom_sha1 = info["sha1"]
    elif copied_rom.is_file():
        info = validate_rom(copied_rom)
        rom_sha1 = info["sha1"]

    if not getattr(args, "force", False) and build_is_current(
        state, rom_sha1, work
    ):
        emit("build is current")
        emit("progress 1 Already built")
        return 0

    if source is None:
        if not copied_rom.is_file():
            raise SystemExit(
                "--prepare needs --game <rom> for the first build"
            )
        source = copied_rom
        info = info or validate_rom(source)
        rom_sha1 = info["sha1"]

    if source.resolve() != copied_rom.resolve():
        needs_copy = True
        if copied_rom.is_file():
            try:
                needs_copy = not copied_rom.samefile(source)
            except OSError:
                needs_copy = True
        if needs_copy and copied_rom.is_file():
            needs_copy = (
                hashlib.sha1(copied_rom.read_bytes()).hexdigest() != rom_sha1
            )
        if needs_copy:
            emit_progress(0.04, "Copying the ROM into the build folder")
            shutil.copy2(source, copied_rom)
        source = copied_rom
    else:
        source = copied_rom
    info = validate_rom(source)
    rom_sha1 = info["sha1"]

    root = install_root()
    # A packaged release keeps its compiler and build tools beside the exe.
    # Put them on PATH before looking for clang++/cmake/ninja.
    bundled = [
        root / "toolchain" / "cmake" / "bin",
        root / "toolchain" / "bin",
        root / "toolchain" / "llvm-mingw" / "bin",
    ]
    paths = [str(path) for path in bundled if path.is_dir()]
    if paths:
        os.environ["PATH"] = os.pathsep.join(paths + [os.environ.get("PATH", "")])
    toolchain = find_toolchain(args.toolchain)
    sdl = find_sdl_prefix(args.sdl3_prefix)
    recompiler = find_recompiler(args.recompiler, work)

    emit(f"ROM: {source}")
    emit(f"game: {info['game_code']} / {info['sha1']}")
    emit(f"work: {work}")
    emit(f"toolchain: {toolchain}")
    emit(f"SDL3: {sdl}")
    emit_progress(0.02, f"ROM checked: {info['game_code']}")

    generate = [
        str(source),
        "--rom-only",
        "--work",
        str(work),
        "--bios-dir",
        str(ROOT / "bios"),
    ]
    if args.overlays:
        generate.append("--overlays")
    if args.no_coverage:
        generate.append("--no-coverage")
    if recompiler is not None:
        generate += ["--recompiler", str(recompiler)]
    framework = root / "third_party" / "ndsrecomp"
    ui = root / "third_party" / "recomp-ui"
    if not framework.is_dir():
        raise SystemExit(
            "release folder is incomplete: missing third_party/ndsrecomp. "
            "Run tools/package_release.py, or use the source checkout."
        )
    if framework.is_dir():
        generate += ["--framework", str(framework)]
    emit("generating banks")
    emit_progress(0.10, "Generating recompiled banks")
    if args.dry_run:
        emit("would run build_ndsrecomp: " + " ".join(generate))
    else:
        # A build that is cut short must never look finished.
        build_state_path(work).unlink(missing_ok=True)
        try:
            build_ndsrecomp.main(generate)
        except SystemExit as error:
            if error.code not in (0, None):
                return int(error.code)

    emit("building runner")
    emit_progress(0.55, "Building the native runner")
    runner = [
        "--work",
        str(work),
        "--toolchain",
        str(toolchain),
        "--sdl3-prefix",
        str(sdl),
        "--jobs",
        str(args.jobs),
    ]
    if args.dry_run:
        emit("would run build_runner: " + " ".join(runner))
        return 0
    if framework.is_dir():
        runner += ["--framework", str(framework)]
    if ui.is_dir():
        runner += ["--ui", str(ui)]
    try:
        build_runner.main(runner)
    except SystemExit as error:
        if error.code not in (0, None):
            return int(error.code)

    build_state_path(work).write_text(
        json.dumps(
            {
                "version": LAUNCHER_VERSION,
                "launcher_sha1": launcher_identity(),
                "game_code": info["game_code"],
                "rom_sha1": info["sha1"],
                "toolchain": str(toolchain),
                "sdl3": str(sdl),
                "built_utc": datetime.now(timezone.utc).isoformat(
                    timespec="seconds"
                ),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    emit("build complete")
    emit("progress 1 Build complete")
    return 0


def play_game(args: argparse.Namespace, extra: list[str]) -> int:
    work = (args.work or DEFAULT_WORK).resolve()
    manifest_path = work / "manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(f"{manifest_path} is missing; run --prepare first")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    copied = work / "input.nds"
    rom = args.rom or args.game
    if rom is not None and rom.suffix.lower() == ".zip":
        rom = copied
    if rom is None:
        rom = copied if copied.is_file() else Path(manifest["rom"]["path"])
    save = args.save_path or (work / "state" / "kirby.sav")
    command = [
        "--work",
        str(work),
        "--rom",
        str(rom),
        "--freebios",
        "--save-path",
        str(save),
        "--",
    ] + extra
    if args.dry_run:
        command.insert(command.index("--"), "--dry-run")
    return play.main(command)


class Tee:
    def __init__(self, callback):
        self.callback = callback

    def write(self, text: str) -> int:
        if text:
            self.callback(text)
        return len(text)

    def flush(self) -> None:
        pass


def gui() -> int:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title("Kirby Mass Attack Recomp")
    root.minsize(760, 560)
    settings_path = settings_file().resolve()
    settings = {}
    if settings_path.is_file():
        try:
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
        except Exception:
            settings = {}

    rom_var = tk.StringVar(value=settings.get("rom", ""))
    work_var = tk.StringVar(value=settings.get("work", str(DEFAULT_WORK)))
    toolchain_var = tk.StringVar(value=settings.get("toolchain", ""))
    sdl_var = tk.StringVar(value=settings.get("sdl3_prefix", ""))
    layout_var = tk.StringVar(value=settings.get("layout", "stacked"))
    scale_var = tk.StringVar(value=settings.get("window_scale", "2"))
    fullscreen_var = tk.StringVar(value=settings.get("fullscreen", "off"))
    supersample_var = tk.StringVar(value=settings.get("supersampling", "1"))
    upscale_var = tk.StringVar(value=settings.get("texture_upscale", "2"))
    aa_var = tk.StringVar(value=settings.get("antialiasing", "0"))
    stylus_var = tk.StringVar(value=settings.get("virtual_stylus", "on"))
    keyboard_var = tk.StringVar(value=settings.get("keyboard_bindings", ""))
    gamepad_var = tk.StringVar(value=settings.get("gamepad_bindings", ""))
    keyboard_preset_var = tk.StringVar(
        value=settings.get(
            "keyboard_preset", "Default (arrows + Z/X/S/A/Q/W)"
        )
    )
    pad_preset_var = tk.StringVar(
        value=settings.get(
            "pad_preset", "D-pad + A/B/X/Y (default)"
        )
    )

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)

    row = 0

    def label_entry(text, variable, browse=None):
        nonlocal row
        ttk.Label(frame, text=text).grid(row=row, column=0, sticky="w", pady=3)
        entry = ttk.Entry(frame, textvariable=variable)
        entry.grid(row=row, column=1, sticky="ew", padx=6, pady=3)
        if browse:
            ttk.Button(frame, text="Browse...", command=browse).grid(
                row=row, column=2, pady=3
            )
        row += 1
        return entry

    def browse_rom():
        path = filedialog.askopenfilename(
            title="Select Kirby Mass Attack (USA) ROM",
            filetypes=[("Nintendo DS ROM", "*.nds"), ("All files", "*.*")],
        )
        if path:
            rom_var.set(path)

    def browse_dir(variable):
        path = filedialog.askdirectory()
        if path:
            variable.set(path)

    label_entry("Kirby Mass Attack (USA) ROM", rom_var, browse_rom)
    label_entry("Build folder", work_var, lambda: browse_dir(work_var))
    label_entry("LLVM-MinGW bin (optional)", toolchain_var, lambda: browse_dir(toolchain_var))
    label_entry("SDL3 prefix (optional)", sdl_var, lambda: browse_dir(sdl_var))

    options = ttk.LabelFrame(frame, text="Display and stylus", padding=8)
    options.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(10, 4))
    row += 1
    pairs = [
        ("Screen layout", layout_var, ["stacked", "separate"]),
        ("Window scale", scale_var, ["1", "2", "3", "4"]),
        ("Fullscreen", fullscreen_var, ["off", "borderless", "exclusive"]),
        ("Supersampling", supersample_var, ["1", "2", "3", "4"]),
        ("Texture upscale", upscale_var, ["1", "2", "4"]),
        ("Antialiasing", aa_var, ["0", "2", "4", "8"]),
        ("Virtual stylus", stylus_var, ["on", "off"]),
    ]
    for index, (text, variable, values) in enumerate(pairs):
        ttk.Label(options, text=text).grid(
            row=index // 2, column=(index % 2) * 2, sticky="w", padx=(0, 4), pady=2
        )
        combo = ttk.Combobox(
            options, textvariable=variable, values=values, width=14, state="readonly"
        )
        combo.grid(row=index // 2, column=(index % 2) * 2 + 1, sticky="w", padx=(0, 16))

    controls = ttk.LabelFrame(frame, text="Controls", padding=8)
    controls.grid(row=row, column=0, columnspan=3, sticky="ew", pady=4)
    row += 1
    ttk.Label(controls, text="Keyboard layout").grid(
        row=0, column=0, sticky="w", padx=(0, 4), pady=2
    )
    keyboard_combo = ttk.Combobox(
        controls,
        textvariable=keyboard_preset_var,
        values=list(KEYBOARD_PRESETS) + ["Custom"],
        width=32,
        state="readonly",
    )
    keyboard_combo.grid(row=0, column=1, sticky="w", padx=(0, 12))
    ttk.Label(controls, text="Controller layout").grid(
        row=1, column=0, sticky="w", padx=(0, 4), pady=2
    )
    pad_combo = ttk.Combobox(
        controls,
        textvariable=pad_preset_var,
        values=list(PAD_PRESETS) + ["Custom"],
        width=32,
        state="readonly",
    )
    pad_combo.grid(row=1, column=1, sticky="w", padx=(0, 12))
    ttk.Label(
        controls,
        text="Bindings: Up, Down, Left, Right, A, B, X, Y, L, R, Start, Select",
        foreground="#666",
    ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))
    ttk.Label(controls, text="Keyboard").grid(
        row=3, column=0, sticky="w", padx=(0, 4)
    )
    ttk.Entry(controls, textvariable=keyboard_var, width=54).grid(
        row=3, column=1, sticky="ew", padx=(0, 12)
    )
    ttk.Label(controls, text="Gamepad").grid(
        row=4, column=0, sticky="w", padx=(0, 4)
    )
    ttk.Entry(controls, textvariable=gamepad_var, width=54).grid(
        row=4, column=1, sticky="ew", padx=(0, 12)
    )

    def apply_keyboard_preset(*_):
        value = KEYBOARD_PRESETS.get(keyboard_preset_var.get())
        if value is not None:
            keyboard_var.set(value)

    def apply_pad_preset(*_):
        value = PAD_PRESETS.get(pad_preset_var.get())
        if value is not None:
            gamepad_var.set(value)

    def mark_keyboard_custom(*_):
        if keyboard_var.get() not in KEYBOARD_PRESETS.values():
            keyboard_preset_var.set("Custom")

    def mark_pad_custom(*_):
        if gamepad_var.get() not in PAD_PRESETS.values():
            pad_preset_var.set("Custom")

    def reset_controls():
        keyboard_preset_var.set("Default (arrows + Z/X/S/A/Q/W)")
        pad_preset_var.set("D-pad + A/B/X/Y (default)")
        keyboard_var.set("")
        gamepad_var.set("")

    keyboard_combo.bind("<<ComboboxSelected>>", apply_keyboard_preset)
    pad_combo.bind("<<ComboboxSelected>>", apply_pad_preset)
    keyboard_var.trace_add("write", mark_keyboard_custom)
    gamepad_var.trace_add("write", mark_pad_custom)
    ttk.Button(controls, text="Reset controls", command=reset_controls).grid(
        row=0, column=2, rowspan=2, padx=(0, 0)
    )
    controls.columnconfigure(1, weight=1)

    saves = ttk.LabelFrame(frame, text="Save data", padding=8)
    saves.grid(row=row, column=0, columnspan=3, sticky="ew", pady=4)
    row += 1

    def current_save() -> Path:
        work = Path(work_var.get()) if work_var.get().strip() else DEFAULT_WORK
        return (work / "state" / "kirby.sav").resolve()

    def on_backup():
        try:
            path = save_tool.backup_save(current_save())
            append(f"backed up save to {path}\n")
        except SystemExit as error:
            append(f"\n{error}\n")

    def on_import():
        path = filedialog.askopenfilename(
            title="Import a Kirby Mass Attack save",
            filetypes=[
                ("Kirby Mass Attack save", "*.sav *.duc"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        try:
            backup = save_tool.import_save(Path(path), current_save())
            if backup:
                append(f"previous save backed up to {backup}\n")
            append(f"imported {path}\n")
        except SystemExit as error:
            append(f"\n{error}\n")

    ttk.Button(saves, text="Back up save", command=on_backup).pack(side="left", padx=4)
    ttk.Button(saves, text="Import save...", command=on_import).pack(side="left", padx=4)

    buttons = ttk.Frame(frame)
    buttons.grid(row=row, column=0, columnspan=3, sticky="ew", pady=8)
    row += 1
    build_button = ttk.Button(buttons, text="Build")
    build_button.pack(side="left", padx=(0, 6))
    play_button = ttk.Button(buttons, text="Play")
    play_button.pack(side="left")

    log = tk.Text(frame, height=14, wrap="word")
    log.grid(row=row, column=0, columnspan=3, sticky="nsew")
    row += 1
    frame.columnconfigure(1, weight=1)
    frame.rowconfigure(row - 1, weight=1)

    def append(text: str) -> None:
        log.insert("end", text)
        log.see("end")
        if _LOG_STREAM is not None:
            _LOG_STREAM.write(text)
            _LOG_STREAM.flush()

    def snapshot() -> dict:
        return {
            "rom": rom_var.get(),
            "work": work_var.get(),
            "toolchain": toolchain_var.get(),
            "sdl3_prefix": sdl_var.get(),
            "layout": layout_var.get(),
            "window_scale": scale_var.get(),
            "fullscreen": fullscreen_var.get(),
            "supersampling": supersample_var.get(),
            "texture_upscale": upscale_var.get(),
            "antialiasing": aa_var.get(),
            "virtual_stylus": stylus_var.get(),
            "keyboard_bindings": keyboard_var.get(),
            "gamepad_bindings": gamepad_var.get(),
            "keyboard_preset": keyboard_preset_var.get(),
            "pad_preset": pad_preset_var.get(),
        }

    def save_settings() -> None:
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(json.dumps(snapshot(), indent=2), encoding="utf-8")

    def extra_args() -> list[str]:
        args = [
            "--screen-layout",
            layout_var.get(),
            "--window-scale",
            scale_var.get(),
            "--fullscreen",
            fullscreen_var.get(),
            "--supersampling",
            supersample_var.get(),
            "--texture-upscale",
            upscale_var.get(),
            "--antialiasing",
            aa_var.get(),
            "--virtual-stylus",
            stylus_var.get(),
        ]
        if keyboard_var.get().strip():
            args += ["--keyboard-bindings", keyboard_var.get().strip()]
        if gamepad_var.get().strip():
            args += ["--gamepad-bindings", gamepad_var.get().strip()]
        return args

    def run_task(task) -> None:
        build_button.state(["disabled"])
        play_button.state(["disabled"])

        def worker():
            try:
                with contextlib.redirect_stdout(Tee(append)):
                    with contextlib.redirect_stderr(Tee(append)):
                        task()
            except SystemExit as error:
                append(f"\n{error}\n")
            except Exception as error:  # pragma: no cover - GUI path
                append(f"\n{type(error).__name__}: {error}\n")
            finally:
                root.after(0, lambda: (
                    build_button.state(["!disabled"]),
                    play_button.state(["!disabled"]),
                ))

        threading.Thread(target=worker, daemon=True).start()

    def on_build():
        rom = rom_var.get().strip()
        if not rom:
            messagebox.showerror("Kirby Mass Attack", "Select your USA ROM first.")
            return
        args = argparse.Namespace(
            game=Path(rom),
            rom=None,
            work=Path(work_var.get()) if work_var.get().strip() else None,
            toolchain=Path(toolchain_var.get()) if toolchain_var.get().strip() else None,
            sdl3_prefix=Path(sdl_var.get()) if sdl_var.get().strip() else None,
            recompiler=None,
            jobs=max(1, os.cpu_count() or 2),
            overlays=True,
            no_coverage=False,
            force=True,
            dry_run=False,
        )
        save_settings()
        append("Building...\n")
        run_task(lambda: prepare(args))

    def on_play():
        save_settings()
        args = argparse.Namespace(
            game=None,
            rom=Path(rom_var.get()) if rom_var.get().strip() else None,
            work=Path(work_var.get()) if work_var.get().strip() else None,
            save_path=None,
            no_save=False,
            dry_run=False,
        )
        append("Starting...\n")
        run_task(lambda: play_game(args, extra_args()))

    build_button.configure(command=on_build)
    play_button.configure(command=on_play)
    root.mainloop()
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="build from the ROM")
    mode.add_argument("--play", action="store_true", help="launch the built game")
    parser.add_argument("--game", type=Path, help="the player's .nds ROM")
    parser.add_argument("--rom", type=Path, help="alias for --game")
    parser.add_argument("--work", type=Path, help="build directory")
    parser.add_argument("--toolchain", type=Path, help="LLVM-MinGW bin directory")
    parser.add_argument("--sdl3-prefix", type=Path, help="SDL3 CMake prefix")
    parser.add_argument("--recompiler", type=Path, help="prebuilt nds_recompile")
    parser.add_argument("--jobs", type=int, default=max(1, os.cpu_count() or 2))
    parser.add_argument(
        "--no-overlays", action="store_false", dest="overlays", help="skip overlay banks"
    )
    parser.add_argument("--no-coverage", action="store_true")
    parser.add_argument("--save-path", type=Path)
    parser.add_argument(
        "--force", action="store_true", help="rebuild even when the build is current"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the build/launch commands only"
    )
    parser.add_argument(
        "extra",
        nargs=argparse.REMAINDER,
        help="runner arguments after -- (display, stylus, bindings)",
    )
    args, unknown = parser.parse_known_args(argv)

    log_base = (
        Path(os.environ["RECOMPLAUNCHER_DATA"])
        if os.environ.get("RECOMPLAUNCHER_DATA")
        else (args.work or DEFAULT_WORK)
    )
    set_log(log_base / "logs" / "launcher.log")

    try:
        if args.prepare:
            if unknown:
                parser.error("unrecognized arguments: " + " ".join(unknown))
            return prepare(args)
        if args.play:
            extra = list(args.extra)
            if extra and extra[0] == "--":
                extra = extra[1:]
            # RecompLauncher appends the chosen settings to start.args; accept
            # those runner options without requiring a literal "--".
            extra = list(unknown) + extra
            return play_game(args, extra)
        if unknown:
            parser.error("unrecognized arguments: " + " ".join(unknown))
        hide_console()
        return gui()
    except SystemExit:
        raise
    except Exception as error:
        emit(f"error: {type(error).__name__}: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
