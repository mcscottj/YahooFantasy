"""Tests for CLI pipeline + report formatting (fixture providers; no network)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from context_check.fixtures_providers import make_fixture_providers
from context_check.pipeline import parse_players_payload, run_context_check
from context_check.report import format_json, format_markdown
from context_check.stats import PlayerStats
from context_check.yahoo_fantasy import PlayerKey

SCRIPTS = Path(__file__).resolve().parents[1]
FIXTURES = SCRIPTS / "fixtures"


class ParsePlayersTests(unittest.TestCase):
    def test_requires_players_array(self) -> None:
        with self.assertRaises(ValueError):
            parse_players_payload({"week": 1})

    def test_parses_fixture_players(self) -> None:
        payload = json.loads((FIXTURES / "players.json").read_text(encoding="utf-8"))
        week, kickoff, players = parse_players_payload(payload)
        self.assertEqual(week, 8)
        self.assertEqual(kickoff, "2026-10-26T17:00")
        self.assertEqual(len(players), 3)
        self.assertEqual(players[0].name, "Patrick Mahomes")
        self.assertEqual(players[0].kickoff_iso, "2026-10-26T17:00")
        self.assertEqual(players[2].venue_team, "ATL")


class OfflinePipelineTests(unittest.TestCase):
    def test_offline_run_produces_tags_and_gaps(self) -> None:
        payload = json.loads((FIXTURES / "players.json").read_text(encoding="utf-8"))
        _, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
        )
        self.assertEqual(len(report.players), 3)

        by_name = {p.name: p for p in report.players}
        lockett = by_name["Tyler Lockett"]
        self.assertIn("first_game_back", lockett.tags)
        self.assertIn("season_underperform", lockett.tags)
        self.assertIn("cold_last_3", lockett.tags)
        self.assertNotIn("stats", lockett.data_gaps)
        self.assertEqual(lockett.season_ppg, 8.0)
        self.assertEqual(lockett.last3_ppg, 4.0)
        self.assertTrue(lockett.suggested_haircut_pct > 0)
        self.assertIsNotNone(lockett.weather)
        self.assertTrue(lockett.weather["dome"])

        mahomes = by_name["Patrick Mahomes"]
        self.assertIn("weather_pass_game", mahomes.tags)
        self.assertIn("cold_last_3", mahomes.tags)  # 12.0 <= 0.7 * 18.5
        self.assertNotIn("stats", mahomes.data_gaps)
        self.assertEqual(mahomes.first_game_back, False)

        tucker = by_name["Justin Tucker"]
        self.assertIn("weather_pass_game", tucker.tags)

    def test_markdown_and_json_round_shape(self) -> None:
        payload = {
            "week": 1,
            "kickoff_iso": "2026-10-26T17:00",
            "players": [
                {
                    "name": "Tyler Lockett",
                    "position": "WR",
                    "nfl_team": "SEA",
                    "opponent": "ATL",
                    "role": "roster",
                    "venue_team": "ATL",
                    "season_ppg": 8.0,
                    "last3_ppg": 4.0,
                }
            ],
        }
        _, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
        )
        md = format_markdown(report)
        self.assertIn("# Context Check — Week 1", md)
        self.assertIn("suggested_haircut_pct:", md)
        self.assertIn("Tyler Lockett", md)

        data = json.loads(format_json(report))
        self.assertEqual(data["week"], 1)
        self.assertEqual(data["players"][0]["name"], "Tyler Lockett")
        self.assertIn("suggested_haircut_pct", data["players"][0])


class ProvidedPpgFormTests(unittest.TestCase):
    def test_parses_ppg_fields(self) -> None:
        week, kickoff, players = parse_players_payload(
            {
                "week": 8,
                "players": [
                    {
                        "name": "A",
                        "position": "WR",
                        "nfl_team": "SEA",
                        "season_ppg": 8.0,
                        "last3_ppg": 4.0,
                        "games_in_last3": 3,
                    }
                ],
            }
        )
        self.assertEqual(players[0].season_ppg, 8.0)
        self.assertEqual(players[0].last3_ppg, 4.0)
        self.assertEqual(players[0].games_in_last3, 3)

    def test_form_tags_from_provided_ppg_no_stats_fetcher(self) -> None:
        # WR floor 9 → underperform; last3 4 <= 0.7*8 → cold
        payload = {
            "week": 8,
            "kickoff_iso": "2026-10-26T17:00",
            "players": [
                {
                    "name": "Cold Wr",
                    "position": "WR",
                    "nfl_team": "SEA",
                    "opponent": "ATL",
                    "role": "roster",
                    "venue_team": "ATL",  # dome → no weather tags
                    "season_ppg": 8.0,
                    "last3_ppg": 4.0,
                }
            ],
        }
        _, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
        )
        p = report.players[0]
        self.assertIn("season_underperform", p.tags)
        self.assertIn("cold_last_3", p.tags)
        self.assertNotIn("stats", p.data_gaps)
        self.assertEqual(p.season_ppg, 8.0)
        self.assertEqual(p.last3_ppg, 4.0)

    def test_missing_ppg_is_stats_data_gap_no_form_tags(self) -> None:
        payload = {
            "week": 8,
            "kickoff_iso": "2026-10-26T17:00",
            "players": [
                {
                    "name": "No Ppg",
                    "position": "QB",
                    "nfl_team": "KC",
                    "opponent": "BUF",
                    "role": "roster",
                    "venue_team": "KC",
                }
            ],
        }
        _, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
        )
        p = report.players[0]
        self.assertIn("stats", p.data_gaps)
        self.assertNotIn("season_underperform", p.tags)
        self.assertNotIn("cold_last_3", p.tags)
        # weather may still apply for outdoor KC
        self.assertIsNone(p.season_ppg)
        self.assertIsNone(p.last3_ppg)

    def test_unparseable_ppg_is_stats_gap_and_run_completes(self) -> None:
        payload = {
            "week": 8,
            "kickoff_iso": "2026-10-26T17:00",
            "players": [
                {
                    "name": "Bad Ppg",
                    "position": "QB",
                    "nfl_team": "KC",
                    "opponent": "BUF",
                    "role": "roster",
                    "venue_team": "KC",
                    "season_ppg": "N/A",
                    "last3_ppg": 12.0,
                },
                {
                    "name": "Cold Wr",
                    "position": "WR",
                    "nfl_team": "SEA",
                    "opponent": "ATL",
                    "role": "roster",
                    "venue_team": "ATL",
                    "season_ppg": 8.0,
                    "last3_ppg": 4.0,
                },
            ],
        }
        _, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
        )
        self.assertEqual(len(report.players), 2)
        bad, good = report.players
        self.assertIn("stats", bad.data_gaps)
        self.assertIsNone(bad.season_ppg)
        self.assertNotIn("season_underperform", bad.tags)
        self.assertNotIn("cold_last_3", bad.tags)
        self.assertNotIn("weather", bad.data_gaps)  # injury/weather still evaluated
        self.assertIsNotNone(bad.weather)
        self.assertNotIn("stats", good.data_gaps)
        self.assertIn("cold_last_3", good.tags)

    def test_non_finite_and_bool_ppg_treated_as_missing(self) -> None:
        for bad in (float("nan"), float("inf"), True):
            payload = {
                "players": [
                    {
                        "name": "X",
                        "position": "WR",
                        "nfl_team": "SEA",
                        "season_ppg": bad,
                        "last3_ppg": 5.0,
                        "games_in_last3": "x",
                    }
                ]
            }
            _, _, players = parse_players_payload(payload)
            self.assertIsNone(players[0].season_ppg)
            self.assertIsNone(players[0].games_in_last3)


class SeasonOnlyAndSportsBackfillTests(unittest.TestCase):
    def test_season_only_underperform_without_cold(self) -> None:
        payload = {
            "week": 8,
            "kickoff_iso": "2026-10-26T17:00",
            "players": [
                {
                    "name": "Season Only",
                    "position": "WR",
                    "nfl_team": "SEA",
                    "opponent": "ATL",
                    "role": "roster",
                    "venue_team": "ATL",
                    "season_ppg": 8.0,
                }
            ],
        }
        _, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
        )
        p = report.players[0]
        self.assertNotIn("stats", p.data_gaps)
        self.assertIn("season_underperform", p.tags)
        self.assertNotIn("cold_last_3", p.tags)
        self.assertEqual(p.season_ppg, 8.0)
        self.assertIsNone(p.last3_ppg)

    def test_fantasy_backfill_fills_recent_form(self) -> None:
        stats = PlayerStats(
            season_ppg=10.0, last3_ppg=6.0, games_played=11, games_in_last3=4
        )
        seen: list[PlayerKey] = []

        def fake_fantasy(key: PlayerKey) -> PlayerStats:
            seen.append(key)
            return stats

        payload = {
            "week": 8,
            "kickoff_iso": "2026-10-26T17:00",
            "players": [
                {
                    "name": "Michael Wilson",
                    "position": "WR",
                    "nfl_team": "ARI",
                    "opponent": "DEN",
                    "role": "fa_target",
                    "venue_team": "ARI",  # dome
                    "yahoo_player_id": "40121",
                    # season known from fantasy page; recent form missing
                    "season_ppg": 9.5,
                }
            ],
        }
        _, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
            fetch_fantasy_stats=fake_fantasy,
        )
        p = report.players[0]
        self.assertEqual(seen[0].yahoo_player_id, "40121")
        self.assertEqual(seen[0].role, "fa_target")
        self.assertNotIn("stats", p.data_gaps)
        self.assertEqual(p.season_ppg, 9.5)  # agent value kept
        self.assertAlmostEqual(p.last3_ppg, 6.0, places=4)
        self.assertIn("cold_last_3", p.tags)  # 6.0 <= 0.7*9.5

    def test_no_backfill_without_fetcher(self) -> None:
        payload = {
            "players": [
                {"name": "Nobody", "position": "WR", "nfl_team": "ARI"}
            ],
        }
        _, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload, fetch_injury=fetch_injury, fetch_weather=fetch_weather
        )
        self.assertIn("stats", report.players[0].data_gaps)


class CliSmokeTests(unittest.TestCase):
    def test_cli_offline_writes_files(self) -> None:
        import importlib.util

        cli_path = SCRIPTS / "context_check.py"
        spec = importlib.util.spec_from_file_location("context_check_cli", cli_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as tmp:
            out_md = Path(tmp) / "context_report.md"
            out_json = Path(tmp) / "context_report.json"
            code = mod.main(
                [
                    "--players",
                    str(FIXTURES / "players.json"),
                    "--out",
                    str(out_md),
                    "--json-out",
                    str(out_json),
                    "--offline",
                    "--fixtures-root",
                    str(FIXTURES),
                ]
            )
            self.assertEqual(code, 0)
            self.assertTrue(out_md.exists())
            self.assertTrue(out_json.exists())
            body = out_md.read_text(encoding="utf-8")
            self.assertIn("Context Check — Week 8", body)
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(len(data["players"]), 3)


if __name__ == "__main__":
    unittest.main()
