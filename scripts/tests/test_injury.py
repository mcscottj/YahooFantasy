"""Tests for injury / first-game-back parsers (HTML fixtures; no live network)."""

from __future__ import annotations

import unittest
from pathlib import Path

from context_check.injury import fetch_first_game_back, parse_first_game_back_html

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

    def test_same_last_name_does_not_match(self) -> None:
        # "Love" must not match Jeremiyah Love's row (old bug).
        html = (FIXTURES / "espn_injury_first_game_back.html").read_text(
            encoding="utf-8"
        )
        self.assertFalse(parse_first_game_back_html(html, player_name="Jordan Love"))
        self.assertFalse(
            parse_first_game_back_html(html, player_name="Christian McCaffrey")
        )

    def test_phrases_do_not_span_other_rows(self) -> None:
        # Kenneth Walker's row has "return ... after missing" but is negated,
        # and no phrase may borrow text from Lockett's row.
        html = (FIXTURES / "espn_injury_first_game_back.html").read_text(
            encoding="utf-8"
        )
        self.assertFalse(
            parse_first_game_back_html(html, player_name="Kenneth Walker III")
        )

    def test_activated_from_ir_kicker_with_pk_alias(self) -> None:
        html = (FIXTURES / "espn_injury_first_game_back.html").read_text(
            encoding="utf-8"
        )
        self.assertTrue(
            parse_first_game_back_html(html, player_name="Joe Example", position="K")
        )

    def test_fetch_returns_none_when_page_has_no_injury_tables(self) -> None:
        self.assertIsNone(
            fetch_first_game_back("Tyler Lockett", html="<html>blocked</html>")
        )

    def test_defense_is_never_flagged(self) -> None:
        self.assertFalse(
            fetch_first_game_back("Bengals", position="DEF", html="<html></html>")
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
