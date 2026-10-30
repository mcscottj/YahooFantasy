"""Tests for Yahoo Sports game-log parse → PPG (fixture HTML; no network)."""

from __future__ import annotations

import unittest
from pathlib import Path

from context_check.yahoo_sports import (
    parse_game_log_html,
    parsed_log_to_player_stats,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "html"


class ParseYahooSportsGameLogTests(unittest.TestCase):
    def test_wr_fixture_weekly_and_ppg(self) -> None:
        html = (FIXTURES / "yahoo_sports_wr_gamelog.html").read_text(
            encoding="utf-8"
        )
        parsed = parse_game_log_html(html, position="WR")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        # Games (55119 half-PPR):
        # 55/10+4*0.5=7.5; 32/10+2=5.2; 30/10+2=5.0; 40/10+1.5+6=11.5; 22/10+1=3.2
        self.assertEqual(len(parsed.weekly_fpts), 5)
        self.assertAlmostEqual(parsed.weekly_fpts[0], 7.5, places=4)
        self.assertAlmostEqual(parsed.weekly_fpts[3], 11.5, places=4)

        stats = parsed_log_to_player_stats(parsed)
        self.assertEqual(stats.games_played, 5)
        self.assertEqual(stats.games_in_last3, 3)
        # last 3 in table order = last three rows: 5.0, 11.5, 3.2 → avg 6.566…
        # Wait: rows are chronologically oldest-first or newest-first?
        # Fixture order: DEN, LAR, DET, SF, SEA — last3 = SF,SEA and DET?
        # points[-3:] = DET(5.0), SF(11.5), SEA(3.2) → 19.7/3
        self.assertAlmostEqual(stats.last3_ppg, (5.0 + 11.5 + 3.2) / 3, places=4)
        self.assertAlmostEqual(
            stats.season_ppg, (7.5 + 5.2 + 5.0 + 11.5 + 3.2) / 5, places=4
        )


if __name__ == "__main__":
    unittest.main()
