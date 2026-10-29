"""Tests for injury / first-game-back parsers (HTML fixtures; no live network)."""

from __future__ import annotations

import unittest
from pathlib import Path

from context_check.injury import parse_first_game_back_html

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "html"


class FirstGameBackTests(unittest.TestCase):
    def test_detects_first_game_back_phrase(self) -> None:
        html = (FIXTURES / "espn_injury_first_game_back.html").read_text(
            encoding="utf-8"
        )
        self.assertTrue(parse_first_game_back_html(html, player_name="Tyler Lockett"))

    def test_healthy_player_not_flagged(self) -> None:
        html = (FIXTURES / "espn_injury_healthy.html").read_text(encoding="utf-8")
        self.assertFalse(
            parse_first_game_back_html(html, player_name="Patrick Mahomes")
        )

    def test_unrelated_player_not_flagged(self) -> None:
        html = (FIXTURES / "espn_injury_first_game_back.html").read_text(
            encoding="utf-8"
        )
        self.assertFalse(
            parse_first_game_back_html(html, player_name="Patrick Mahomes")
        )


if __name__ == "__main__":
    unittest.main()
