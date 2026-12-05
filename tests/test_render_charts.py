#!/usr/bin/env python3
"""Tests for the README chart renderer."""

from __future__ import annotations

import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import render_charts  # noqa: E402


class ChartTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads(
            (Path(__file__).resolve().parent.parent / "progress.json").read_text(
                encoding="utf-8"
            )
        )

    def test_progress_svg_is_valid_and_lists_milestones(self) -> None:
        svg = render_charts.progress_svg(self.data)
        root = ET.fromstring(svg)
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        self.assertIn("PORT PROGRESS", svg)
        self.assertIn("BOOT TO TITLE", svg)
        self.assertIn(f"STATUS / {self.data['status'].upper()}", svg)

    def test_pipeline_svg_is_valid(self) -> None:
        root = ET.fromstring(render_charts.pipeline_svg())
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")


if __name__ == "__main__":
    unittest.main()
