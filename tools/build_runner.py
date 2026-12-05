#!/usr/bin/env python3
"""Configure and build the ndsrecomp runner for the generated Kirby banks.

The runner is a separate upstream CMake project. On Windows the verified
toolchain is LLVM-MinGW (Clang targeting x86_64-w64-windows-gnu); MSVC is not
supported by the runner sources. This script builds the headless runner by
default, which is enough to bring up the boot path and inspect the debug server.

Prerequisites:
    python tools/build_ndsrecomp.py <rom>      # generated banks + manifest
    git submodule update --init --recursive    # ndsrecomp + recomp-ui
    LLVM-MinGW bin directory on PATH, or --toolchain <dir>

Usage:
    python tools/build_runner.py --work work/ndsrecomp
    python tools/build_runner.py --work work/ndsrecomp --toolchain "C:/llvm-mingw/bin"
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = (
    Path(sys._MEIPASS)
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[1]
)
DEFAULT_FRAMEWORK = ROOT / "third_party" / "ndsrecomp"
DEFAULT_UI = ROOT / "third_party" / "recomp-ui"
DEFAULT_WORK = ROOT / "work" / "ndsrecomp"
IS_WINDOWS = os.name == "nt"
IS_MACOS = sys.platform == "darwin"


def find_toolchain(explicit: Path | None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(explicit)
    on_path = (
        shutil.which("clang++.exe")
        or shutil.which("clang++")
        or shutil.which("g++")
    )
    if on_path:
        candidates.append(Path(on_path).parent)
    if os.name == "nt":
        candidates += [
            Path("C:/Program Files/LLVM/bin"),
            Path("C:/msys64/mingw64/bin"),
        ]
    for candidate in candidates:
        if (
            (candidate / "clang++").is_file()
            or (candidate / "clang++.exe").is_file()
            or (candidate / "g++").is_file()
        ):
            return candidate
    if os.name == "nt":
        raise SystemExit(
            "LLVM-MinGW not found. Install it and put its bin directory on PATH, "
            "or pass --toolchain <dir>. The runner does not build with MSVC."
        )
    raise SystemExit(
        "A C++ compiler was not found. Install clang++ or g++, or pass "
        "--toolchain <dir>."
    )


def compiler_paths(toolchain: Path) -> tuple[Path, Path]:
    if (toolchain / "clang++").is_file() or (toolchain / "clang++.exe").is_file():
        suffix = ".exe" if os.name == "nt" else ""
        return toolchain / f"clang{suffix}", toolchain / f"clang++{suffix}"
    return toolchain / "gcc", toolchain / "g++"


def check_toolchain(toolchain: Path) -> None:
    _, cxx = compiler_paths(toolchain)
    result = subprocess.run(
        [str(cxx), "--version"], capture_output=True, text=True, check=True
    )
    text = result.stdout.lower()
    if "windows-gnu" not in text and os.name == "nt":
        raise SystemExit(
            f"{cxx} is not targeting x86_64-w64-windows-gnu:\n{result.stdout}"
        )
    print(f"toolchain: {cxx}")


def apply_runner_patch(framework: Path) -> None:
    source = framework / "runner" / "src" / "debug_server.cpp"
    if not source.is_file():
        raise SystemExit(f"runner sources not found under {framework}")
    text = source.read_text(encoding="utf-8", errors="ignore")
    guarded = re.search(
        r'#if defined\(NDS_ARM9_DYNARMIC\)\s*\r?\n'
        r'#include "arm9_native\.h"\s*\r?\n'
        r'#endif',
        text,
    )
    if not guarded:
        return
    # Edit the copy in place instead of `git apply`: a release ships the
    # framework sources without the submodule's .git directory.
    patched = (
        text[: guarded.start()]
        + '#include "arm9_native.h"'
        + text[guarded.end() :]
    )
    source.write_text(patched, encoding="utf-8")
    print("applied local headless debug-server patch")


ACHIEVEMENTS_MARKER = "# KMA Recomp Achievements bridge"


def apply_achievements_patch(framework: Path) -> None:
    """Add the optional Recomp Achievements bridge to the runner sources."""
    src = framework / "runner" / "src"
    cmake = framework / "runner" / "CMakeLists.txt"
    if not src.is_dir() or not cmake.is_file():
        return
    for name in ("recomp_achievements_bridge.cpp", "recomp_achievements_bridge.h"):
        shutil.copy2(ROOT / "patches" / "ndsrecomp" / name, src / name)

    frontend = src / "frontend.cpp"
    text = frontend.read_text(encoding="utf-8", errors="ignore")
    changed = False
    if '#include "recomp_achievements_bridge.h"' not in text:
        text = text.replace(
            '#include "frontend.h"',
            '#include "frontend.h"\n#include "recomp_achievements_bridge.h"',
            1,
        )
        changed = True
    if "kma_achievements_frame();" not in text:
        text = text.replace(
            "        publish_input_debug();",
            "        publish_input_debug();\n        kma_achievements_frame();",
            1,
        )
        changed = True
    if changed:
        frontend.write_text(text, encoding="utf-8")
        print("added Recomp Achievements frame hook")

    cmake_text = cmake.read_text(encoding="utf-8", errors="ignore")
    if ACHIEVEMENTS_MARKER in cmake_text:
        return
    sdk = framework.parent / "RecompAchievements" / "sdk"
    if not (sdk / "CMakeLists.txt").is_file():
        print("warning: third_party/RecompAchievements/sdk is missing")
        return
    cmake_text += f"""

{ACHIEVEMENTS_MARKER}
set(KMA_ACH_SDK "${{CMAKE_CURRENT_LIST_DIR}}/../../RecompAchievements/sdk")
if(EXISTS "${{KMA_ACH_SDK}}/CMakeLists.txt")
    add_subdirectory("${{KMA_ACH_SDK}}" "${{CMAKE_BINARY_DIR}}/recomp-achievements" EXCLUDE_FROM_ALL)
    target_sources(nds_runner PRIVATE src/recomp_achievements_bridge.cpp)
    target_link_libraries(nds_runner PRIVATE rl_achievements)
endif()
"""
    cmake.write_text(cmake_text, encoding="utf-8")
    print("added Recomp Achievements CMake target")


MENU_MARKER = "// KMA runtime settings menu"


def apply_runtime_menu_patch(framework: Path, ui: Path) -> None:
    """Install the themed in-game settings menu and its monochrome theme.

    Both submodules are shipped unmodified, so every local change is applied
    here. The menu is split into a model include (items + callbacks) and a
    presentation include (windows/renderers) so it can live inside the runner's
    existing frontend translation unit without a second build target.
    """
    src = framework / "runner" / "src"
    if not src.is_dir():
        return
    patches = ROOT / "patches" / "ndsrecomp"
    for name in ("runtime_menu_core.inc", "runtime_menu_apply.inc"):
        source = patches / name
        if source.is_file():
            shutil.copy2(source, src / name)

    frontend = src / "frontend.cpp"
    if not frontend.is_file():
        return
    text = frontend.read_text(encoding="utf-8", errors="ignore")
    if MENU_MARKER not in text:
        start = text.find("constexpr const char* kRuntimeMouseSensitivityKey =")
        end = text.find("bool runtime_menu_key_input(SDL_Scancode scancode,",
                        start)
        if start >= 0 and end > start:
            text = (
                text[:start]
                + MENU_MARKER
                + " (installed by tools/build_runner.py).\n"
                + '#include "runtime_menu_core.inc"\n\n'
                + text[end:]
            )

        start = text.find(
            "    RuntimeMenuState runtime_menu_state{&options, &running, false};"
        )
        end = text.find("    if (!runtime_ui) {", start)
        if start >= 0 and end > start:
            text = (
                text[:start]
                + "    RuntimeMenuState runtime_menu_state{&options, &running, false};\n"
                + "    RecompRuntimeUi* runtime_ui =\n"
                + "        kma_create_runtime_menu(runtime_menu_state);\n"
                + text[end:]
            )

        anchor = "} // namespace\n\nint nds_run_interactive_frontend"
        if anchor in text:
            text = text.replace(
                anchor,
                '#include "runtime_menu_apply.inc"\n\n'
                + "} // namespace\n\nint nds_run_interactive_frontend",
                1,
            )

        text = text.replace(
            "    const bool virtual_stylus_available =\n",
            "    bool virtual_stylus_available =\n",
            1,
        )
        for old, new in (
            ("    const int bottom_logical_width = presentation.separate",
             "    int bottom_logical_width = presentation.separate"),
            ("    const int bottom_content_left =",
             "    int bottom_content_left ="),
            ("    const int top_content_left = presentation.separate",
             "    int top_content_left = presentation.separate"),
            ("    const NdsLogicalRect stacked_top_screen{",
             "    NdsLogicalRect stacked_top_screen{"),
            ("    const NdsLogicalRect stacked_bottom_touch{",
             "    NdsLogicalRect stacked_bottom_touch{"),
        ):
            text = text.replace(old, new, 1)

        apply_anchor = """        if (focus_release_pending) {
            if (!any_presentation_window_focused()) {
                release_relative_mouse();
                clear_tab_turbo();
            }
            focus_release_pending = false;
        }
"""
        apply_block = apply_anchor + """
        // Apply Esc-menu changes after the event queue, so a layout change has
        // finished consuming this frame's events before its windows die.
        if (runtime_menu_state.apply_flags) {
            if (runtime_menu_state.apply_flags & kRuntimeApplyLayout)
                release_relative_mouse();
            if ((runtime_menu_state.apply_flags &
                 kRuntimeApplyRelativeMouse) &&
                !options.relative_mouse_touch)
                release_relative_mouse();
            if ((runtime_menu_state.apply_flags & kRuntimeApplyVirtualStylus) &&
                !options.virtual_stylus.enabled)
                clear_virtual_stylus();
            const KmaRuntimeApplyResult menu_apply =
                kma_apply_runtime_menu_settings(
                    runtime_menu_state, presentation, virtual_stylus_available);
            if (menu_apply == KmaRuntimeApplyResult::Rebuilt ||
                menu_apply == KmaRuntimeApplyResult::Failed) {
                bottom_logical_width = presentation.separate
                    ? presentation.screen_widths[1]
                    : presentation.canvas_width;
                bottom_content_left =
                    (bottom_logical_width - kScreenWidth) / 2;
                top_content_left = presentation.separate
                    ? 0
                    : (presentation.canvas_width -
                       presentation.screen_widths[0]) / 2;
                stacked_top_screen = {top_content_left, 0,
                                      presentation.screen_widths[0],
                                      kScreenHeight};
                stacked_bottom_touch = {bottom_content_left, kScreenHeight,
                                        kScreenWidth, kScreenHeight};
                for (int screen = 0; screen < 2; ++screen)
                    presentation_window_focused[screen] =
                        presentation.windows[screen] &&
                        (SDL_GetWindowFlags(presentation.windows[screen]) &
                         SDL_WINDOW_INPUT_FOCUS) != 0;
                blend_cache.valid = false;
                mouse_down = false;
                touch_release_pending = false;
                nds_set_touch(0, 0, false);
                if (menu_apply == KmaRuntimeApplyResult::Rebuilt)
                    std::fprintf(stderr,
                                 "[sdl] presentation rebuilt: %s layout\\n",
                                 nds_screen_layout_name(options.screen_layout));
            }
        }
"""
        if apply_anchor in text:
            text = text.replace(apply_anchor, apply_block, 1)
        frontend.write_text(text, encoding="utf-8")
        print("added themed runtime settings menu")

    apply_recomp_ui_patch(ui)


WINDOW_BRANDING_MARKER = "// KMA window branding"


def apply_window_branding_patch(framework: Path) -> None:
    """Use the project name and mark in the runner's game windows."""
    src = framework / "runner" / "src"
    if not src.is_dir():
        return
    icon = ROOT / "patches" / "ndsrecomp" / "window_icon.inc"
    if icon.is_file():
        shutil.copy2(icon, src / "window_icon.inc")

    frontend = src / "frontend.cpp"
    if not frontend.is_file():
        return
    text = frontend.read_text(encoding="utf-8", errors="ignore")
    if WINDOW_BRANDING_MARKER in text:
        return

    anchor = (
        "SDL_Window* create_window(const char* title, int x, int y, int w, int h,"
    )
    if anchor not in text:
        return
    text = text.replace(
        anchor,
        WINDOW_BRANDING_MARKER
        + "\n"
        + '#include "window_icon.inc"\n\n'
        + anchor,
        1,
    )

    windows_anchor = """    } else {
        presentation.windows[1] = presentation.windows[0];
        presentation.renderers[1] = presentation.renderers[0];
    }
"""
    if windows_anchor in text:
        text = text.replace(
            windows_anchor,
            windows_anchor
            + """
    for (int screen = 0; screen < 2; ++screen)
        kma_set_window_icon(presentation.windows[screen]);
""",
            1,
        )

    text = text.replace(
        "ndsrecomp firmware preview", "Kirby Mass Attack Recomp"
    )
    text = text.replace(
        "ndsrecomp - Top Screen", "Kirby Mass Attack Recomp - Top Screen"
    )
    text = text.replace(
        "ndsrecomp - Bottom Screen", "Kirby Mass Attack Recomp - Bottom Screen"
    )
    text = text.replace(
        '"ndsrecomp - " + savestate_notice',
        '"Kirby Mass Attack Recomp - " + savestate_notice',
    )
    frontend.write_text(text, encoding="utf-8")
    print("added Kirby window title and icon")


def apply_recomp_ui_patch(ui: Path) -> None:
    """Add the launcher-matching monochrome theme to recomp-ui."""
    theme = ui / "src" / "common" / "launcher_theme.h"
    snippet_source = ROOT / "patches" / "ndsrecomp" / "launcher_theme_kirby.inc"
    if theme.is_file() and snippet_source.is_file():
        text = theme.read_text(encoding="utf-8", errors="ignore")
        if "launcher_theme_kirby" not in text:
            snippet = snippet_source.read_text(encoding="utf-8")
            comment = "// Pick a built-in theme by name"
            function = (
                "static inline LauncherTheme launcher_theme_by_name"
                "(const char* name) {"
            )
            if comment in text and function in text:
                text = text.replace(comment, snippet + "\n" + comment, 1)
                branch = (
                    function
                    + "\n    if (name && (name[0] == 'k' || name[0] == 'K') &&"
                    + "\n        (name[1] == 'i' || name[1] == 'I'))"
                    + "\n        return launcher_theme_kirby();"
                )
                text = text.replace(function, branch, 1)
                theme.write_text(text, encoding="utf-8")
                print("added Kirby monochrome runtime theme")

    runtime = ui / "src" / "common" / "recomp_runtime_ui.c"
    if runtime.is_file():
        text = runtime.read_text(encoding="utf-8", errors="ignore")
        changed = False
        old_help = (
            'const char *help = "UP/DOWN SELECT  LEFT/RIGHT CHANGE  '
            'ENTER ACCEPT";'
        )
        new_help = 'const char *help = "UP/DOWN  LEFT/RIGHT  ENTER";'
        if old_help in text:
            text = text.replace(old_help, new_help, 1)
            changed = True
        old_outline = (
            "    outline(pixels,width,height,pitch,panel_x,panel_y,panel_w,"
            "panel_h,\n            scale,accent);"
        )
        new_outline = (
            "    outline(pixels,width,height,pitch,panel_x,panel_y,panel_w,"
            "panel_h,\n"
            '            scale, ui->config.theme && strcmp(ui->config.theme, '
            '"kirby") == 0\n'
            "                       ? border : accent);"
        )
        if old_outline in text:
            text = text.replace(old_outline, new_outline, 1)
            changed = True
        old_panel = (
            "    rect(pixels,width,height,pitch,panel_x,panel_y,panel_w,panel_h,"
            "panel,\n         (unsigned)(238.0f * ui->opacity));"
        )
        new_panel = (
            "    const unsigned panel_alpha = ui->config.theme &&\n"
            '        strcmp(ui->config.theme, "kirby") == 0\n'
            "            ? (unsigned)(255.0f * ui->opacity)\n"
            "            : (unsigned)(238.0f * ui->opacity);\n"
            "    rect(pixels,width,height,pitch,panel_x,panel_y,panel_w,panel_h,"
            "panel,panel_alpha);"
        )
        if old_panel in text:
            text = text.replace(old_panel, new_panel, 1)
            changed = True
        if changed:
            runtime.write_text(text, encoding="utf-8")
            print("themed the runtime menu presentation")


def copy_sdl3_runtime(prefix: Path, runner: Path) -> None:
    if IS_WINDOWS:
        candidates = list(prefix.rglob("SDL3.dll"))
        if not candidates:
            print(f"warning: SDL3.dll was not found under {prefix}")
            return
        preferred = next(
            (path for path in candidates if "x86_64-w64-mingw32" in path.parts),
            candidates[0],
        )
        target = runner.parent / "SDL3.dll"
        shutil.copy2(preferred, target)
        print(f"SDL3 runtime: {target}")
        return

    if IS_MACOS:
        candidates = list(prefix.rglob("libSDL3*.dylib"))
        preferred = next(
            (path for path in candidates if path.name == "libSDL3.dylib"),
            candidates[0] if candidates else None,
        )
        target_name = "libSDL3.dylib"
    else:
        candidates = list(prefix.rglob("libSDL3.so*"))
        preferred = next(
            (path for path in candidates if path.name == "libSDL3.so.0"),
            candidates[0] if candidates else None,
        )
        target_name = "libSDL3.so.0"
    if preferred is None:
        print(f"warning: an SDL3 shared library was not found under {prefix}")
        return
    target = runner.parent / target_name
    shutil.copy2(preferred, target)
    alias = runner.parent / ("libSDL3.dylib" if IS_MACOS else "libSDL3.so")
    if alias != target and not alias.exists():
        try:
            alias.symlink_to(target_name)
        except OSError:
            shutil.copy2(target, alias)
    print(f"SDL3 runtime: {target}")


def copy_mingw_runtime(toolchain: Path, runner: Path) -> None:
    if not IS_WINDOWS:
        return
    for name in ("libc++.dll", "libunwind.dll", "libwinpthread-1.dll"):
        source = toolchain / name
        if source.is_file():
            target = runner.parent / name
            shutil.copy2(source, target)
            print(f"MinGW runtime: {target}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--framework", type=Path, default=DEFAULT_FRAMEWORK)
    parser.add_argument("--ui", type=Path, default=DEFAULT_UI)
    parser.add_argument("--toolchain", type=Path)
    parser.add_argument("--jobs", type=int, default=max(1, os.cpu_count() or 2))
    parser.add_argument(
        "--sdl3-prefix",
        type=Path,
        help="SDL3 development prefix; omit for a headless runner",
    )
    args = parser.parse_args(argv)

    work = args.work.resolve()
    framework = args.framework.resolve()
    ui = args.ui.resolve()
    manifest_path = work / "manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(
            f"{manifest_path} is missing; run tools/build_ndsrecomp.py first"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rom_sha1 = manifest["rom"]["sha1"]
    title_dir = Path(manifest["generated"])
    platform_dir = Path(manifest["platform_generated"])
    if not title_dir.is_dir() or not platform_dir.is_dir():
        raise SystemExit("generated bank directories are missing; rerun build_ndsrecomp")

    game_config = work / "game.toml"
    if not game_config.is_file():
        game_config.write_text(
            "\n".join(
                [
                    "[game]",
                    f'sha1 = "{rom_sha1}"',
                    "",
                    "[system]",
                    'startup_mode = "automatic"',
                    "",
                    "[cartridge]",
                    'save_type = "flash"',
                    "save_size = 262144",
                    "",
                    "[display]",
                    'screen_layout = "stacked"',
                    "",
                ]
            ),
            encoding="utf-8",
        )

    if not (ui / "src" / "common" / "recomp_runtime_ui.c").is_file():
        raise SystemExit(
            f"recomp-ui not found at {ui}; run "
            "`git submodule update --init --recursive`"
        )

    toolchain = find_toolchain(args.toolchain)
    check_toolchain(toolchain)
    clang, clangxx = compiler_paths(toolchain)

    apply_runner_patch(framework)
    apply_achievements_patch(framework)
    apply_runtime_menu_patch(framework, ui)
    apply_window_branding_patch(framework)
    build_dir = work / "runner"
    configure = [
        "cmake",
        "-S",
        str(framework / "runner"),
        "-B",
        str(build_dir),
        "-G",
        "Ninja",
        "-DCMAKE_BUILD_TYPE=RelWithDebInfo",
        f"-DCMAKE_C_COMPILER={clang}",
        f"-DCMAKE_CXX_COMPILER={clangxx}",
        "-DNDS_BOOTSTRAP_FIRMWARE=ON",
        "-DNDS_ENABLE_COMPUTE_RENDERER=OFF",
        f"-DNDS_GENERATED_DIR={platform_dir}",
        f"-DNDS_TITLE_BANK_DIR={title_dir}",
        f"-DNDS_TITLE_ROM_SHA1={rom_sha1}",
        f"-DNDS_RECOMP_UI_ROOT={ui}",
    ]
    if args.sdl3_prefix:
        configure += [
            "-DNDS_SDL_BACKEND=SDL3",
            f"-DCMAKE_PREFIX_PATH={args.sdl3_prefix.resolve()}",
        ]
    else:
        configure += ["-DNDS_SDL_BACKEND=NONE"]
    if IS_MACOS:
        configure += ["-DCMAKE_OSX_DEPLOYMENT_TARGET=12.0"]

    env = os.environ.copy()
    env["PATH"] = str(toolchain) + os.pathsep + env.get("PATH", "")
    print("configuring runner")
    subprocess.run(configure, check=True, env=env)
    print("building nds_runner")
    subprocess.run(
        [
            "cmake",
            "--build",
            str(build_dir),
            "--target",
            "nds_runner",
            "--parallel",
            str(args.jobs),
        ],
        check=True,
        env=env,
    )

    candidates = [
        build_dir / "nds_runner.exe",
        build_dir / "nds_runner",
        build_dir / "Release" / "nds_runner.exe",
    ]
    runner = next((path for path in candidates if path.is_file()), None)
    if runner is None:
        raise SystemExit(f"nds_runner was not produced under {build_dir}")
    copy_mingw_runtime(toolchain, runner)
    if args.sdl3_prefix:
        copy_sdl3_runtime(args.sdl3_prefix.resolve(), runner)
    build_info = {
        "platform": sys.platform,
        "runner": str(runner),
        "toolchain": str(toolchain),
        "sdl3_prefix": str(args.sdl3_prefix.resolve()) if args.sdl3_prefix else None,
        "built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (work / "build-info.json").write_text(
        json.dumps(build_info, indent=2), encoding="utf-8"
    )
    print(f"runner: {runner}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
