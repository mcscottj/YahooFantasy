"""Tests for Open-Meteo weather + stadium dome handling (mocked HTTP)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from context_check.stadiums import get_stadium
from context_check.weather import (
    WeatherSnapshot,
    build_open_meteo_url,
    parse_open_meteo_forecast,
    weather_for_game,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


class StadiumMapTests(unittest.TestCase):
    def test_known_outdoor_team(self) -> None:
        info = get_stadium("BAL")
        self.assertIsNotNone(info)
        assert info is not None
        self.assertFalse(info["dome"])
        self.assertGreater(info["lat"], 0)

    def test_known_dome_team(self) -> None:
        info = get_stadium("DET")
        self.assertIsNotNone(info)
        assert info is not None
        self.assertTrue(info["dome"])

    def test_unknown_team(self) -> None:
        self.assertIsNone(get_stadium("XXX"))


class ParseOpenMeteoTests(unittest.TestCase):
    def test_picks_hour_nearest_kickoff(self) -> None:
        payload = json.loads(
            (FIXTURES / "open_meteo_forecast.json").read_text(encoding="utf-8")
        )
        snap = parse_open_meteo_forecast(payload, kickoff_iso="2026-10-26T17:00")
        self.assertIsInstance(snap, WeatherSnapshot)
        self.assertAlmostEqual(snap.wind_mph, 18.5, places=1)
        self.assertEqual(snap.precip_pct, 55)

    def test_kickoff_with_utc_offset_is_converted(self) -> None:
        payload = json.loads(
            (FIXTURES / "open_meteo_forecast.json").read_text(encoding="utf-8")
        )
        # 17:00 Eastern == 21:00Z in October (EDT); used to raise TypeError.
        snap = parse_open_meteo_forecast(payload, kickoff_iso="2026-10-26T21:00:00Z")
        self.assertIsNotNone(snap)
        assert snap is not None
        self.assertAlmostEqual(snap.wind_mph, 18.5, places=1)
        snap2 = parse_open_meteo_forecast(
            payload, kickoff_iso="2026-10-26T17:00:00-04:00"
        )
        self.assertEqual(snap, snap2)

    def test_kickoff_outside_forecast_window_returns_none(self) -> None:
        payload = json.loads(
            (FIXTURES / "open_meteo_forecast.json").read_text(encoding="utf-8")
        )
        self.assertIsNone(
            parse_open_meteo_forecast(payload, kickoff_iso="2026-12-25T17:00")
        )

    def test_empty_hourly_returns_none(self) -> None:
        self.assertIsNone(
            parse_open_meteo_forecast({"hourly": {}}, kickoff_iso="2026-10-26T17:00")
        )


class WeatherForGameTests(unittest.TestCase):
    def test_dome_skips_fetch_and_returns_clear(self) -> None:
        calls: list[str] = []

        def fetch(url: str) -> dict:
            calls.append(url)
            return {}

        snap = weather_for_game(
            nfl_team="DET",
            kickoff_iso="2026-10-26T17:00",
            fetch_json=fetch,
        )
        self.assertEqual(calls, [])
        self.assertIsNotNone(snap)
        assert snap is not None
        self.assertTrue(snap.dome)
        self.assertEqual(snap.wind_mph, 0.0)
        self.assertEqual(snap.precip_pct, 0)

    def test_outdoor_uses_open_meteo(self) -> None:
        payload = json.loads(
            (FIXTURES / "open_meteo_forecast.json").read_text(encoding="utf-8")
        )

        def fetch(url: str) -> dict:
            self.assertIn("api.open-meteo.com", url)
            self.assertIn("latitude=", url)
            return payload

        snap = weather_for_game(
            nfl_team="BAL",
            kickoff_iso="2026-10-26T17:00",
            fetch_json=fetch,
        )
        self.assertIsNotNone(snap)
        assert snap is not None
        self.assertFalse(snap.dome)
        self.assertAlmostEqual(snap.wind_mph, 18.5, places=1)
        self.assertEqual(snap.precip_pct, 55)

    def test_unknown_team_returns_none(self) -> None:
        self.assertIsNone(
            weather_for_game(
                nfl_team="XXX",
                kickoff_iso="2026-10-26T17:00",
                fetch_json=lambda u: {},
            )
        )

    def test_build_url_includes_hourly_fields(self) -> None:
        url = build_open_meteo_url(lat=39.278, lon=-76.6227)
        self.assertIn("wind_speed_10m", url)
        self.assertIn("precipitation_probability", url)
        self.assertIn("wind_speed_unit=mph", url)


if __name__ == "__main__":
    unittest.main()
