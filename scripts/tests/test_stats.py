"""Tests for public stats parsers (HTML fixtures; no live network)."""

from __future__ import annotations

import unittest
from pathlib import Path

from context_check.stats import PlayerStats, parse_player_stats_html

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "html"


class ParsePlayerStatsTests(unittest.TestCase):
    def test_parses_season_and_last3_ppg(self) -> None:
        html = (FIXTURES / "espn_player_stats.html").read_text(encoding="utf-8")
        stats = parse_player_stats_html(html)
        self.assertIsInstance(stats, PlayerStats)
        # (13+14.5+4+6+2.2+3.8+3.5) / 7 = 47.0 / 7 ≈ 6.714
        self.assertAlmostEqual(stats.season_ppg, 47.0 / 7, places=2)
        # last 3: 2.2, 3.8, 3.5 → 9.5 / 3
        self.assertAlmostEqual(stats.last3_ppg, 9.5 / 3, places=2)
        self.assertEqual(stats.games_played, 7)
        self.assertEqual(stats.games_in_last3, 3)

    def test_underperform_fixture_last3_cold(self) -> None:
        html = (FIXTURES / "espn_player_stats_underperform.html").read_text(
            encoding="utf-8"
        )
        stats = parse_player_stats_html(html)
        self.assertEqual(stats.games_played, 6)
        self.assertAlmostEqual(stats.season_ppg, 45.0 / 6, places=2)
        self.assertAlmostEqual(stats.last3_ppg, 12.0 / 3, places=2)
        self.assertEqual(stats.games_in_last3, 3)

    def test_empty_table_returns_none_or_zero_games(self) -> None:
        stats = parse_player_stats_html("<html><body>No stats</body></html>")
        self.assertIsNone(stats)


if __name__ == "__main__":
    unittest.main()
