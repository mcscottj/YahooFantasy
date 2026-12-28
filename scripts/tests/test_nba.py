"""Tests for the NBA H2H points context check (fixtures; no network)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from context_check.nba import (
    NbaPlayerInput,
    haircut_pct,
    parse_nba_payload,
    run_nba_check,
    suggest_tags,
)
from context_check.nba_schedule import (
    back_to_backs,
    fetch_games,
    normalize_team,
    parse_scoreboard,
    team_game_days,
    yahoo_week_bounds,
)

SCRIPTS = Path(__file__).resolve().parents[1]
FIXTURES = SCRIPTS / "fixtures" / "nba"
MON = date(2026, 12, 28)


def _fixture_fetch(day: date):
    path = FIXTURES / f"scoreboard_{day.strftime('%Y%m%d')}.json"
    return json.loads(path.read_text()) if path.exists() else {"events": []}


def _week_games():
    start, end = yahoo_week_bounds(MON)
    return fetch_games(start, end, _fixture_fetch)


class ScheduleTests(unittest.TestCase):
    def test_week_bounds_monday_to_sunday(self) -> None:
        self.assertEqual(yahoo_week_bounds(date(2026, 12, 31)), (MON, date(2027, 1, 3)))
        self.assertEqual(yahoo_week_bounds(MON)[0], MON)

    def test_normalize_team_aliases(self) -> None:
        for raw, want in [("GS", "GSW"), ("ny", "NYK"), ("UTAH", "UTA"), ("WSH", "WAS"), ("PHO", "PHX"), ("LAL", "LAL")]:
            self.assertEqual(normalize_team(raw), want)

    def test_parse_scoreboard_home_away(self) -> None:
        games = parse_scoreboard(_fixture_fetch(MON), MON)
        self.assertEqual([(g.away, g.home) for g in games], [("BOS", "LAL"), ("GSW", "DEN")])

    def test_team_days_and_back_to_backs(self) -> None:
        games = _week_games()
        lal = team_game_days(games, "LAL")
        self.assertEqual(len(lal), 4)
        self.assertEqual(back_to_backs(lal), 2)
        self.assertEqual(back_to_backs(team_game_days(games, "BOS")), 1)
        self.assertEqual(len(team_game_days(games, "GS")), 2)


class RulesTests(unittest.TestCase):
    def test_cold_recent_needs_ratio_and_games(self) -> None:
        cold = NbaPlayerInput("A", "PG", "LAL", season_fpg=40, recent_fpg=30, games_in_recent=3)
        self.assertEqual(suggest_tags(cold), ["cold_recent"])
        few = NbaPlayerInput("A", "PG", "LAL", season_fpg=40, recent_fpg=20, games_in_recent=2)
        self.assertEqual(suggest_tags(few), [])
        warm = NbaPlayerInput("A", "PG", "LAL", season_fpg=40, recent_fpg=31, games_in_recent=5)
        self.assertEqual(suggest_tags(warm), [])

    def test_haircut_stacks_and_caps(self) -> None:
        self.assertEqual(haircut_pct(["first_game_back", "cold_recent"]), 25)
        self.assertEqual(haircut_pct(["first_game_back", "minutes_limit", "cold_recent"]), 35)
        self.assertEqual(haircut_pct(["cold_recent", "cold_recent"]), 10)

    def test_payload_requires_fields(self) -> None:
        with self.assertRaises(ValueError):
            parse_nba_payload({"players": [{"name": "X", "position": "C"}]})


class ReportTests(unittest.TestCase):
    def setUp(self) -> None:
        payload = json.loads((FIXTURES / "players.json").read_text())
        self.report = run_nba_check(payload, _week_games(), MON)
        self.by_name = {p.name: p for p in self.report.players}

    def test_weekly_projection_uses_games_left(self) -> None:
        lebron = self.by_name["LeBron James"]
        self.assertEqual(lebron.games_left, 4)
        self.assertEqual(lebron.weekly_proj, 180.0)
        self.assertEqual(lebron.game_days, ["Mon", "Tue", "Thu", "Fri"])

    def test_tagged_player_is_discounted(self) -> None:
        tatum = self.by_name["Jayson Tatum"]
        self.assertEqual(tatum.tags, ["first_game_back", "cold_recent"])
        self.assertEqual(tatum.adjusted_fpg, 36.0)
        self.assertEqual(tatum.weekly_proj, 144.0)

    def test_as_of_midweek_counts_remaining_games_only(self) -> None:
        payload = json.loads((FIXTURES / "players.json").read_text())
        report = run_nba_check(payload, _week_games(), date(2026, 12, 31))
        lebron = next(p for p in report.players if p.name == "LeBron James")
        self.assertEqual(lebron.games_left, 2)

    def test_gaps_for_missing_stats_and_schedule(self) -> None:
        self.assertEqual(self.by_name["Mystery Guy"].data_gaps, ["stats"])
        payload = json.loads((FIXTURES / "players.json").read_text())
        no_sched = run_nba_check(payload, None, MON)
        self.assertIn("schedule", no_sched.players[0].data_gaps)
        self.assertIsNone(no_sched.players[0].weekly_proj)


class CliTests(unittest.TestCase):
    def test_offline_cli_writes_report(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "r.md"
            res = subprocess.run(
                [sys.executable, str(SCRIPTS / "nba_context_check.py"), "--players",
                 str(FIXTURES / "players.json"), "--out", str(out), "--offline"],
                capture_output=True, text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            text = out.read_text()
            self.assertIn("NBA Context Check", text)
            self.assertIn("| LeBron James |", text)
            self.assertIn("## Free-agent targets", text)
            self.assertIn("- **4**: BOS, LAL", text)


if __name__ == "__main__":
    unittest.main()
