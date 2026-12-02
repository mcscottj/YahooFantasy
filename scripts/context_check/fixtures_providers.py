"""Offline / fixture-backed providers for dry-runs (no network)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .injury import parse_first_game_back_html
from .stats import PlayerStats, parse_player_stats_html
from .weather import WeatherSnapshot, parse_open_meteo_forecast
from .stadiums import get_stadium

DEFAULT_FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def make_fixture_providers(fixtures_root: Path | None = None):
    """Return (fetch_stats, fetch_injury, fetch_weather) callables using local files."""
    root = fixtures_root or DEFAULT_FIXTURES
    html = root / "html"
    forecast_path = root / "open_meteo_forecast.json"
    forecast = json.loads(forecast_path.read_text(encoding="utf-8"))

    # Name → which stats HTML to use (deterministic smoke map).
    stats_map = {
        "patrick mahomes": "espn_player_stats.html",
        "tyler lockett": "espn_player_stats_underperform.html",
        "justin tucker": "espn_player_stats.html",
    }
    injury_html_fgb = (html / "espn_injury_first_game_back.html").read_text(
        encoding="utf-8"
    )
    injury_html_healthy = (html / "espn_injury_healthy.html").read_text(
        encoding="utf-8"
    )

    def fetch_stats(espn_player_id: str) -> Optional[PlayerStats]:
        # Offline mode: espn_player_id is treated as a fixture key or ignored;
        # callers should pass a name-keyed id like "fixture:patrick-mahomes".
        key = espn_player_id.lower().removeprefix("fixture:")
        # Also allow mapping via known fixture filenames.
        filename = stats_map.get(key.replace("-", " "))
        if filename is None:
            # Try direct filename
            candidate = html / espn_player_id
            if candidate.exists():
                return parse_player_stats_html(
                    candidate.read_text(encoding="utf-8")
                )
            return None
        return parse_player_stats_html(
            (html / filename).read_text(encoding="utf-8")
        )

    def fetch_injury(player_name: str, position: str | None = None) -> Optional[bool]:
        # Prefer first-game-back fixture when the player is listed there.
        if parse_first_game_back_html(
            injury_html_fgb, player_name=player_name, position=position
        ):
            return True
        return parse_first_game_back_html(
            injury_html_healthy, player_name=player_name, position=position
        )

    def fetch_weather(nfl_team: str, kickoff_iso: str) -> Optional[WeatherSnapshot]:
        stadium = get_stadium(nfl_team)
        if stadium is None:
            return None
        if stadium["dome"]:
            return WeatherSnapshot(
                wind_mph=0.0,
                precip_pct=0.0,
                dome=True,
                city=stadium["city"],
            )
        snap = parse_open_meteo_forecast(forecast, kickoff_iso=kickoff_iso)
        if snap is None:
            return None
        return WeatherSnapshot(
            wind_mph=snap.wind_mph,
            precip_pct=snap.precip_pct,
            dome=False,
            city=stadium["city"],
        )

    return fetch_stats, fetch_injury, fetch_weather
