#!/usr/bin/env python3
"""Automated smoke test for the native Kirby Mass Attack build.

This drives the headless debug server through the same input path used during
bring-up and checks that each screen transition actually changes the
framebuffer. It also checks that the SPU is producing non-silent samples.

It needs the ROM, generated banks and runner, so it is a local test rather than
a CI test. Screenshots are written under work/smoke/ for manual review.

Usage:
    python tools/smoke_test.py
    python tools/smoke_test.py --rom "Kirby Mass Attack (USA).nds" --freebios
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORK = ROOT / "work" / "ndsrecomp"
DEFAULT_SDL = ROOT / "work" / "toolchains" / "SDL3-devel-3.4.10" / "SDL3-3.4.10"
ORACLE = ROOT / "third_party" / "ndsrecomp" / "oracle"
sys.path.insert(0, str(ORACLE))

try:
    from _client import DebugClient
except Exception as error:  # pragma: no cover - local tool
    raise SystemExit(f"cannot import the ndsrecomp debug client: {error}")


class Smoke:
    def __init__(self) -> None:
        self.failures = 0

    def check(self, name: str, condition: bool, detail: str = "") -> None:
        status = "PASS" if condition else "FAIL"
        print(f"[{status}] {name}{(': ' + detail) if detail else ''}")
        if not condition:
            self.failures += 1


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def find_toolchain(explicit: Path | None) -> Path | None:
    if explicit:
        return explicit
    found = shutil_which("clang++.exe") or shutil_which("clang++")
    return Path(found).parent if found else None


def shutil_which(name: str) -> str | None:
    import shutil

    return shutil.which(name)


def sdl_bin(prefix: Path) -> Path | None:
    for dll in prefix.rglob("SDL3.dll"):
        if "x86_64-w64-mingw32" in dll.parts:
            return dll.parent
    return None


class Runner:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.work = args.work.resolve()
        manifest = json.loads((self.work / "manifest.json").read_text(encoding="utf-8"))
        self.rom = args.rom or Path(manifest["rom"]["path"])
        self.freebios = args.freebios or bool(manifest.get("rom_only"))
        self.port = free_port()
        self.out = args.out.resolve()
        self.out.mkdir(parents=True, exist_ok=True)
        self.log = (self.out / "smoke.log").open("wb")
        self.process: subprocess.Popen | None = None
        self.client: DebugClient | None = None

    def start(self) -> None:
        if not (self.work / "runner" / "nds_runner.exe").is_file():
            raise SystemExit("runner is missing; run tools/build_runner.py")
        if not self.rom.is_file():
            raise SystemExit(f"ROM not found: {self.rom}")
        bios = self.args.bios.resolve()
        command = [
            str(self.work / "runner" / "nds_runner.exe"),
            str(bios),
            "1000000000",
            "--rom",
            str(self.rom),
            "--config",
            str(self.work / "game.toml"),
            "--serve",
            "--port",
            str(self.port),
            "--coverage-manifest",
            str(self.out / "coverage.json"),
            "--diagnostics-dir",
            str(self.out / "diagnostics"),
            "--no-save",
        ]
        if self.freebios:
            command += ["--freebios", "--generated-firmware", "--boot", "direct"]
        else:
            command += [
                "--boot",
                "firmware",
                "--firmware-path",
                str(self.args.firmware.resolve()),
            ]
        env = os.environ.copy()
        toolchain = find_toolchain(self.args.toolchain)
        sdl = sdl_bin(self.args.sdl3_prefix)
        paths = [str(path) for path in (sdl, toolchain) if path]
        if paths:
            env["PATH"] = os.pathsep.join(paths + [env.get("PATH", "")])
        self.process = subprocess.Popen(
            command,
            cwd=self.work,
            env=env,
            stdout=self.log,
            stderr=subprocess.STDOUT,
        )
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise SystemExit(f"runner exited with {self.process.returncode}")
            try:
                self.client = DebugClient(port=self.port, timeout=120)
                self.client.ping()
                return
            except OSError:
                time.sleep(0.2)
        raise SystemExit("debug server did not start")

    def frame(self, count: int) -> None:
        assert self.client is not None
        self.client.cmd("run_to_event", event="vblank9", count=count, stall=120000000)

    def tap(self, x: int, y: int, frame_no: int, hold: int = 4, wait: int = 45) -> int:
        assert self.client is not None
        self.client.cmd("touch", x=x, y=y, down=True)
        self.frame(frame_no + hold)
        self.client.cmd("touch", x=x, y=y, down=False)
        self.frame(frame_no + hold + wait)
        return frame_no + hold + wait

    def hold(self, x: int, y: int, frames: int) -> None:
        assert self.client is not None
        self.client.cmd("touch", x=x, y=y, down=True)
        self.frame(frames)

    def release(self, x: int, y: int) -> None:
        assert self.client is not None
        self.client.cmd("touch", x=x, y=y, down=False)

    def capture(self, name: str) -> dict[str, bytes]:
        assert self.client is not None
        frames: dict[str, bytes] = {}
        for engine in ("A", "B"):
            result = self.client.cmd("framebuffer", engine=engine)
            data = bytes.fromhex(result["rgb"])
            frames[engine] = data
            Image.frombytes("RGB", (result["w"], result["h"]), data).save(
                self.out / f"{name}-{engine}.png"
            )
        return frames

    def stop(self) -> None:
        if self.client:
            self.client.close()
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=15)
        self.log.close()


def diff(a: bytes, b: bytes) -> int:
    return sum(1 for left, right in zip(a, b) if left != right)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--rom", type=Path)
    parser.add_argument("--bios", type=Path, default=ROOT / "bios")
    parser.add_argument("--firmware", type=Path, default=ROOT / "bios" / "firmware-MACg.bin")
    parser.add_argument("--freebios", action="store_true")
    parser.add_argument("--toolchain", type=Path)
    parser.add_argument("--sdl3-prefix", type=Path, default=DEFAULT_SDL)
    parser.add_argument("--out", type=Path, default=ROOT / "work" / "smoke")
    args = parser.parse_args(argv)

    smoke = Smoke()
    runner = Runner(args)
    try:
        runner.start()
        runner.frame(600)
        title = runner.capture("title")

        frame_no = runner.tap(128, 96, 600)
        runner.frame(700)
        files = runner.capture("file-select")
        smoke.check("title -> file select", diff(title["B"], files["B"]) > 5000)

        frame_no = runner.tap(40, 62, 720)
        runner.frame(800)
        mode = runner.capture("select-mode")
        smoke.check("file select -> select mode", diff(files["B"], mode["B"]) > 5000)

        frame_no = runner.tap(150, 68, 820)
        runner.frame(1400)
        story = runner.capture("story")
        smoke.check("story intro", diff(mode["B"], story["B"]) > 5000)

        frame_no = 1400
        for _ in range(40):
            frame_no += 50
            runner.tap(220, 178, frame_no, hold=3, wait=50)
            frame_no += 50
        runner.frame(frame_no + 300)
        frame_no += 300
        stage = runner.capture("stage-select")
        smoke.check("story -> stage select", diff(story["B"], stage["B"]) > 5000)

        frame_no += 100
        runner.hold(35, 94, frame_no + 60)
        runner.release(35, 94)
        runner.frame(frame_no + 410)
        frame_no += 410
        info = runner.capture("stage-info")
        smoke.check("stage info card", diff(stage["B"], info["B"]) > 3000)

        frame_no += 100
        runner.client.cmd("touch", x=35, y=100, down=True)
        for step in range(1, 9):
            runner.client.cmd("touch", x=35, y=100 - step * 5, down=True)
            runner.frame(frame_no + step * 3)
        runner.release(34, 62)
        runner.frame(frame_no + 350)
        frame_no += 350

        frame_no += 100
        runner.hold(34, 62, frame_no + 90)
        runner.release(34, 62)
        runner.frame(frame_no + 1590)
        frame_no += 1590
        tutorial = runner.capture("tutorial")
        smoke.check("stage entry / tutorial", diff(info["B"], tutorial["B"]) > 5000)

        frame_no = runner.tap(128, 96, frame_no, hold=5, wait=300)
        frame_no = runner.tap(128, 96, frame_no, hold=5, wait=300)
        runner.frame(frame_no + 500)
        frame_no += 500
        level = runner.capture("level")
        smoke.check("tutorial -> level", diff(tutorial["B"], level["B"]) > 5000)

        frame_no += 100
        runner.hold(150, 100, frame_no + 60)
        for step in range(1, 7):
            runner.client.cmd("touch", x=150 + step * 8, y=100, down=True)
            runner.frame(frame_no + 60 + step * 5)
        runner.release(198, 100)
        runner.frame(frame_no + 600)
        frame_no += 600
        star = runner.capture("star")
        smoke.check("star input", diff(level["B"], star["B"]) > 1000)

        meta = runner.client.cmd("audio_samples", start=1 << 40, count=1)
        audio = runner.client.cmd(
            "audio_samples", start=int(meta.get("oldest", 0)), count=4096
        )
        samples = bytes.fromhex(audio.get("pcm_s16le", ""))
        peak = max(
            (
                abs(int.from_bytes(samples[index : index + 2], "little", signed=True))
                for index in range(0, len(samples) - 1, 2)
            ),
            default=0,
        )
        smoke.check(
            "audio samples",
            int(audio.get("produced", 0)) > 0 and peak > 0,
            f"peak={peak}",
        )

        coverage = runner.client.cmd("static_coverage")
        tier3_arm9 = int(coverage.get("tier3_entries9", 0))
        smoke.check(
            "ARM9 hot paths native",
            tier3_arm9 < 2_000_000,
            f"tier3_entries9={tier3_arm9}",
        )

        (runner.out / "result.json").write_text(
            json.dumps(
                {
                    "failures": smoke.failures,
                    "audio_peak": peak,
                    "tier3_entries9": tier3_arm9,
                    "tier3_entries7": int(coverage.get("tier3_entries7", 0)),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"artifacts: {runner.out}")
        return 0 if smoke.failures == 0 else 1
    finally:
        runner.stop()


if __name__ == "__main__":
    raise SystemExit(main())
