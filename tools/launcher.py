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
DEFAULT_WORK = ROOT / "work" / "launcher"
DEFAULT_SDL = ROOT / "work" / "toolchains" / "SDL3-devel-3.4.10" / "SDL3-3.4.10"


def install_root() -> Path:
    """Release folder, or the repository when running from source."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return ROOT


def emit(message: str) -> None:
    # A PyInstaller windowed exe has no stdout; the console builder does.
    if sys.stdout is not None:
        print(message, flush=True)


def emit_progress(fraction: float, message: str) -> None:
    """RecompLauncher reads `<0-1> <text>` lines as build progress."""
    emit(f"{max(0.0, min(1.0, fraction)):.3f} {message}")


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


def prepare(args: argparse.Namespace) -> int:
    rom = (args.game or args.rom)
    if rom is None:
        raise SystemExit("--prepare needs --game <rom>")
    rom = rom.resolve()
    info = validate_rom(rom)
    work = (args.work or DEFAULT_WORK).resolve()
    work.mkdir(parents=True, exist_ok=True)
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

    emit(f"ROM: {rom}")
    emit(f"game: {info['game_code']} / {info['sha1']}")
    emit(f"work: {work}")
    emit(f"toolchain: {toolchain}")
    emit(f"SDL3: {sdl}")
    emit_progress(0.02, f"ROM checked: {info['game_code']}")

    generate = [
        str(rom),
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
    root = install_root()
    framework = root / "third_party" / "ndsrecomp"
    ui = root / "third_party" / "recomp-ui"
    if framework.is_dir():
        generate += ["--framework", str(framework)]
    emit("generating banks")
    emit_progress(0.10, "Generating recompiled banks")
    if args.dry_run:
        emit("would run build_ndsrecomp: " + " ".join(generate))
    else:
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

    emit("build complete")
    emit_progress(1.0, "Build complete")
    return 0


def play_game(args: argparse.Namespace, extra: list[str]) -> int:
    work = (args.work or DEFAULT_WORK).resolve()
    manifest_path = work / "manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(f"{manifest_path} is missing; run --prepare first")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rom = args.rom or args.game or Path(manifest["rom"]["path"])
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
    settings_path = (ROOT / "work" / "launcher-settings.json").resolve()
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
        }

    def save_settings() -> None:
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(json.dumps(snapshot(), indent=2), encoding="utf-8")

    def extra_args() -> list[str]:
        return [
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
        )
        append("Starting...\n")
        run_task(lambda: play_game(args, extra_args()))

    build_button.configure(command=on_build)
    play_button.configure(command=on_play)
    root.mainloop()
    return 0


def main(argv: list[str] | None = None) -> int:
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
        "--dry-run", action="store_true", help="print the build/launch commands only"
    )
    parser.add_argument(
        "extra",
        nargs=argparse.REMAINDER,
        help="runner arguments after -- (display, stylus, bindings)",
    )
    args, unknown = parser.parse_known_args(argv)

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
    return gui()


if __name__ == "__main__":
    raise SystemExit(main())
