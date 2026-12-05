#!/usr/bin/env python3
"""Tests for the original Recomp Achievements list and badge set."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACHIEVEMENTS = ROOT / "achievements"


class AchievementListTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads(
            (ACHIEVEMENTS / "kirby-mass-attack.json").read_text(encoding="utf-8")
        )

    def test_list_header(self) -> None:
        self.assertEqual(self.data["format"], 1)
        self.assertEqual(self.data["game"], "kirby-mass-attack-recomp")
        self.assertEqual(self.data["source"], "memory")
        self.assertEqual(self.data["console"], "nds")
        self.assertEqual(
            self.data["copies"],
            ["sha1:90052239cb1598da0a44ce70d516fb82bd1a83d5"],
        )
        self.assertTrue(self.data["versions"])

    def test_achievements_are_well_formed(self) -> None:
        items = self.data["achievements"]
        self.assertEqual(len(items), 10)
        ids = [item["id"] for item in items]
        self.assertEqual(ids, list(range(1, 11)))
        for item in items:
            self.assertTrue(item["title"])
            self.assertTrue(item["description"])
            self.assertIn(item["points"], (5, 10, 25, 50))
            self.assertTrue(item.get("trigger") or item.get("event"))
            if item.get("trigger"):
                self.assertRegex(item["trigger"], r"^0x[HXW][0-9A-Fa-f]+")

    def test_badges_exist(self) -> None:
        for item in self.data["achievements"]:
            matches = list(
                (ACHIEVEMENTS / "badges").glob(f"{item['id']:02d}-*.png")
            )
            self.assertEqual(len(matches), 1, item["title"])
        self.assertTrue((ACHIEVEMENTS / "badges" / "set-icon.png").is_file())


if __name__ == "__main__":
    unittest.main()
