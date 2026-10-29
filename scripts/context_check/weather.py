"""Open-Meteo weather at kickoff for outdoor venues (no API key)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Optional

from .stadiums import get_stadium

JsonFetchFn = Callable[[str], dict[str, Any]]

OPEN_METEO_BASE = "https://api.open-meteo.com/v1/forecast"


@dataclass(frozen=True)
class WeatherSnapshot:
    wind_mph: float
    precip_pct: float
    dome: bool
    city: str


def build_open_meteo_url(*, lat: float, lon: float) -> str:
    return (
        f"{OPEN_METEO_BASE}"
        f"?latitude={lat}&longitude={lon}"
        f"&hourly=wind_speed_10m,precipitation_probability"
        f"&wind_speed_unit=mph"
        f"&timezone=America%2FNew_York"
        f"&forecast_days=7"
    )


def parse_open_meteo_forecast(
    payload: dict[str, Any],
    *,
    kickoff_iso: str,
) -> Optional[WeatherSnapshot]:
    """Pick the hourly sample nearest to kickoff; return wind + precip."""
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    winds = hourly.get("wind_speed_10m") or []
    precips = hourly.get("precipitation_probability") or []
    if not times or not winds or not precips:
        return None
    if not (len(times) == len(winds) == len(precips)):
        return None

    kickoff = _parse_iso(kickoff_iso)
    best_i = 0
    best_delta: Optional[float] = None
    for i, t in enumerate(times):
        try:
            ts = _parse_iso(t)
        except ValueError:
            continue
        delta = abs((ts - kickoff).total_seconds())
        if best_delta is None or delta < best_delta:
            best_delta = delta
            best_i = i

    wind = winds[best_i]
    precip = precips[best_i]
    if wind is None or precip is None:
        return None
    return WeatherSnapshot(
        wind_mph=float(wind),
        precip_pct=float(precip),
        dome=False,
        city="",
    )


def weather_for_game(
    *,
    nfl_team: str,
    kickoff_iso: str,
    fetch_json: JsonFetchFn | None = None,
) -> Optional[WeatherSnapshot]:
    """Resolve stadium weather for the home team's venue.

    Dome venues skip the network call and return clear conditions (no weather tags).
    Returns None when the team is unknown or the forecast fetch/parse fails.
    """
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

    url = build_open_meteo_url(lat=stadium["lat"], lon=stadium["lon"])
    try:
        payload = (fetch_json or _default_fetch_json)(url)
        snap = parse_open_meteo_forecast(payload, kickoff_iso=kickoff_iso)
    except Exception:
        return None
    if snap is None:
        return None
    return WeatherSnapshot(
        wind_mph=snap.wind_mph,
        precip_pct=snap.precip_pct,
        dome=False,
        city=stadium["city"],
    )


def _parse_iso(value: str) -> datetime:
    # Open-Meteo hourly times look like 2026-10-26T17:00 (no tz).
    cleaned = value.replace("Z", "+00:00")
    if len(cleaned) == 16:
        return datetime.fromisoformat(cleaned)
    return datetime.fromisoformat(cleaned)


def _default_fetch_json(url: str) -> dict[str, Any]:
    import httpx

    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.get(url, headers={"User-Agent": "yahoofantasy-context-check/0.1"})
        resp.raise_for_status()
        return resp.json()
