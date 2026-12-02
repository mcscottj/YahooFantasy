"""Tests for Yahoo Fantasy league stat views → form PPG (fixture HTML; no network)."""

from __future__ import annotations

import unittest
from datetime import date
from pathlib import Path

from context_check.yahoo_fantasy import (
    FantasyStatsSource,
    PlayerKey,
    default_season,
    normalize_name,
    parse_players_page,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "html"
SEASON_HTML = (FIXTURES / "yahoo_fantasy_team_season.html").read_text(encoding="utf-8")
L4W_HTML = (FIXTURES / "yahoo_fantasy_team_l4w.html").read_text(encoding="utf-8")


def _fake_fetch(calls: list[str]):
    def fetch(url: str) -> str:
        calls.append(url)
        if "stat1=S_L4W" in url:
            return L4W_HTML
        if "stat1=S_S_2026" in url:
            return SEASON_HTML
        return "<html></html>"

    return fetch


class ParsePlayersPageTests(unittest.TestCase):
    def test_reads_gp_and_fan_pts_by_header(self) -> None:
        rows = {r.player_id: r for r in parse_players_page(L4W_HTML)}
        love = rows["32696"]
        self.assertEqual(love.name, "Jordan Love")
        self.assertEqual(love.games, 3)
        self.assertAlmostEqual(love.fan_pts, 58.60)
        conner = rows["30218"]
        self.assertIsNone(conner.games)  # "-" on IR

    def test_unrelated_html_returns_empty(self) -> None:
        self.assertEqual(parse_players_page("<table><tr><td>x</td></tr></table>"), [])


class FantasyStatsSourceTests(unittest.TestCase):
    def test_roster_player_uses_team_page_and_league_points(self) -> None:
        calls: list[str] = []
        src = FantasyStatsSource(
            league_id="55119", team_id="4", season=2026, fetch=_fake_fetch(calls)
        )
        stats = src.stats_for(
            PlayerKey(name="Jordan Love", position="QB", yahoo_player_id="32696")
        )
        self.assertIsNotNone(stats)
        assert stats is not None
        season_row = {r.player_id: r for r in parse_players_page(SEASON_HTML)}["32696"]
        self.assertAlmostEqual(
            stats.season_ppg, season_row.fan_pts / season_row.games, places=4
        )
        self.assertAlmostEqual(stats.last3_ppg, 58.60 / 3, places=4)
        self.assertEqual(stats.games_in_last3, 3)
        # Sanity: a QB's real fantasy PPG, not the old 35+ PPG bug.
        self.assertLess(stats.season_ppg, 30)
        self.assertTrue(all("status=4" in c for c in calls))
        self.assertEqual(len(calls), 2)  # one page per view

    def test_pages_are_cached_across_players(self) -> None:
        calls: list[str] = []
        src = FantasyStatsSource(
            league_id="55119", team_id="4", season=2026, fetch=_fake_fetch(calls)
        )
        src.stats_for(PlayerKey(name="Jordan Love", position="QB"))
        src.stats_for(PlayerKey(name="Jaylen Warren", position="RB"))
        self.assertEqual(len(calls), 2)

    def test_no_games_means_no_stats(self) -> None:
        src = FantasyStatsSource(
            league_id="55119", team_id="4", season=2026, fetch=_fake_fetch([])
        )
        self.assertIsNone(
            src.stats_for(PlayerKey(name="James Conner", position="RB"))
        )

    def test_missing_player_returns_none_and_stops_paging(self) -> None:
        calls: list[str] = []
        src = FantasyStatsSource(
            league_id="55119", team_id=None, season=2026, fetch=lambda u: (calls.append(u), "<html></html>")[1]
        )
        self.assertIsNone(
            src.stats_for(PlayerKey(name="Ghost", position="WR", role="fa_target"))
        )
        self.assertEqual(len(calls), 1)
        self.assertIn("status=A&pos=WR", calls[0])

    def test_fetch_errors_become_none(self) -> None:
        def boom(url: str) -> str:
            raise RuntimeError("rate limited")

        src = FantasyStatsSource(league_id="55119", team_id="4", season=2026, fetch=boom)
        self.assertIsNone(src.stats_for(PlayerKey(name="Jordan Love", position="QB")))


class HelperTests(unittest.TestCase):
    def test_normalize_name(self) -> None:
        self.assertEqual(normalize_name("James Cook III"), "james cook")
        self.assertEqual(normalize_name("D'Andre Swift"), "d andre swift")

    def test_default_season(self) -> None:
        self.assertEqual(default_season(date(2026, 12, 2)), 2026)
        self.assertEqual(default_season(date(2027, 1, 10)), 2026)


if __name__ == "__main__":
    unittest.main()
