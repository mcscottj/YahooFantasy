"""Tests for CLI pipeline + report formatting (fixture providers; no network)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from context_check.fixtures_providers import make_fixture_providers
from context_check.pipeline import parse_players_payload, run_context_check
from context_check.report import format_json, format_markdown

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
        for row in payload["players"]:
            row["espn_player_id"] = f"fixture:{row['name'].lower()}"
        fetch_stats, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_stats=fetch_stats,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
        )
        self.assertEqual(len(report.players), 3)

        by_name = {p.name: p for p in report.players}
        lockett = by_name["Tyler Lockett"]
        self.assertIn("first_game_back", lockett.tags)
        self.assertTrue(lockett.suggested_haircut_pct > 0)
        self.assertIsNotNone(lockett.weather)
        self.assertTrue(lockett.weather["dome"])

        mahomes = by_name["Patrick Mahomes"]
        self.assertIn("weather_pass_game", mahomes.tags)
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
                    "espn_player_id": "fixture:tyler lockett",
                }
            ],
        }
        fetch_stats, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_stats=fetch_stats,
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
