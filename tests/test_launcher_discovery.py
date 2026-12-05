#!/usr/bin/env python3
"""Tests for launcher payload/compiler discovery."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import launcher  # noqa: E402


class DiscoveryTests(unittest.TestCase):
    def test_search_roots_finds_a_checkout_parent(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            install = repo / "dist"
            (repo / "third_party" / "ndsrecomp").mkdir(parents=True)
            install.mkdir()
            with mock.patch.object(launcher, "install_root", return_value=install), \
                 mock.patch.object(launcher, "ROOT", install):
                roots = launcher.search_roots()
            self.assertEqual(roots, [install.resolve(), repo.resolve()])

    def test_install_path_falls_back_to_the_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            install = repo / "dist"
            (repo / "third_party" / "ndsrecomp").mkdir(parents=True)
            install.mkdir()
            with mock.patch.object(launcher, "install_root", return_value=install), \
                 mock.patch.object(launcher, "ROOT", install):
                found = launcher.find_install_path("third_party/ndsrecomp")
            self.assertEqual(found, (repo / "third_party" / "ndsrecomp").resolve())

    def test_relative_build_info_paths_resolve_against_the_root(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            (repo / "work" / "ndsrecomp").mkdir(parents=True)
            toolchain = repo / "dist" / "test" / "toolchain" / "llvm-mingw" / "bin"
            toolchain.mkdir(parents=True)
            (repo / "work" / "ndsrecomp" / "build-info.json").write_text(
                json.dumps(
                    {"toolchain": "dist/test/toolchain/llvm-mingw/bin"}
                ),
                encoding="utf-8",
            )
            paths = launcher._last_build_paths([repo], "toolchain")
            self.assertEqual(paths, [toolchain])

    @unittest.skipUnless(os.name == "nt", "Windows toolchain discovery")
    def test_empty_toolchain_field_prefers_the_release_toolchain(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            install = repo / "dist"
            (repo / "third_party" / "ndsrecomp").mkdir(parents=True)
            bindir = install / "toolchain" / "llvm-mingw" / "bin"
            bindir.mkdir(parents=True)
            (bindir / "clang++.exe").write_bytes(b"")

            stale = repo / "work" / "old-toolchain" / "bin"
            stale.mkdir(parents=True)
            (stale / "clang++.exe").write_bytes(b"")
            (repo / "work" / "ndsrecomp").mkdir(parents=True)
            (repo / "work" / "ndsrecomp" / "build-info.json").write_text(
                json.dumps({"toolchain": str(stale)}), encoding="utf-8"
            )

            with mock.patch.object(launcher, "install_root", return_value=install), \
                 mock.patch.object(launcher, "ROOT", install):
                found = launcher.find_toolchain(None)
            self.assertEqual(found, bindir.resolve())


if __name__ == "__main__":
    unittest.main()
