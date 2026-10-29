"""Tag rules and haircut stacking (pure functions; no network)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

HAIRCUTS: dict[str, int] = {
    "first_game_back": 20,
    "season_underperform": 15,
    "cold_last_3": 10,
    "weather_pass_game": 10,
    "weather_kick": 15,
}

FORM_TAGS: frozenset[str] = frozenset({"season_underperform", "cold_last_3"})

SEASON_FLOORS_PPG: dict[str, float] = {
    "QB": 15,
    "RB": 10,
    "WR": 9,
    "TE": 7,
    "K": 7,
    "DEF": 7,
}

PASS_GAME_POSITIONS: frozenset[str] = frozenset({"QB", "WR", "TE", "K"})

FORM_CAP_PCT = 25
OVERALL_CAP_PCT = 40
COLD_RATIO = 0.70
MIN_GAMES_FOR_COLD = 2
WIND_PASS_MPH = 15
WIND_KICK_MPH = 20
PRECIP_PASS_PCT = 50


@dataclass(frozen=True)
class FormInputs:
    position: str
    season_ppg: float
    last3_ppg: float
    games_in_last3: int


@dataclass(frozen=True)
class HaircutResult:
    tags: list[str]
    suggested_haircut_pct: int


def season_underperform(ppg: float, position: str) -> bool:
    floor = SEASON_FLOORS_PPG.get(position.upper())
    if floor is None:
        return False
    return ppg < floor


def cold_last_3(season_ppg: float, last3_ppg: float, games_in_last3: int) -> bool:
    if games_in_last3 < MIN_GAMES_FOR_COLD:
        return False
    if season_ppg <= 0:
        return False
    return last3_ppg <= season_ppg * COLD_RATIO


def weather_tags_for(
    *,
    position: str,
    dome: bool,
    wind_mph: float,
    precip_pct: float,
) -> list[str]:
    if dome:
        return []
    pos = position.upper()
    tags: list[str] = []
    adverse_pass = wind_mph >= WIND_PASS_MPH or precip_pct >= PRECIP_PASS_PCT
    if adverse_pass and pos in PASS_GAME_POSITIONS:
        tags.append("weather_pass_game")
    if pos == "K" and wind_mph >= WIND_KICK_MPH:
        tags.append("weather_kick")
    return tags


def apply_haircuts(tags: Sequence[str]) -> HaircutResult:
    known = [t for t in tags if t in HAIRCUTS]
    ordered: list[str] = []
    seen: set[str] = set()
    for t in known:
        if t not in seen:
            ordered.append(t)
            seen.add(t)

    form_total = sum(HAIRCUTS[t] for t in ordered if t in FORM_TAGS)
    form_total = min(form_total, FORM_CAP_PCT)
    non_form = sum(HAIRCUTS[t] for t in ordered if t not in FORM_TAGS)
    total = min(form_total + non_form, OVERALL_CAP_PCT)
    return HaircutResult(tags=ordered, suggested_haircut_pct=total)


def suggest_tags(
    *,
    form: FormInputs | None,
    first_game_back: bool | None,
    dome: bool,
    wind_mph: float,
    precip_pct: float,
    data_gap: bool = False,
    position: str | None = None,
) -> list[str]:
    """Build ordered tags from available facts. Do not invent form/injury on data_gap."""
    tags: list[str] = []

    if not data_gap and first_game_back is True:
        tags.append("first_game_back")

    if not data_gap and form is not None:
        if season_underperform(form.season_ppg, form.position):
            tags.append("season_underperform")
        if cold_last_3(form.season_ppg, form.last3_ppg, form.games_in_last3):
            tags.append("cold_last_3")

    weather_position = (
        form.position if form is not None else (position or "")
    )
    if weather_position:
        tags.extend(
            weather_tags_for(
                position=weather_position,
                dome=dome,
                wind_mph=wind_mph,
                precip_pct=precip_pct,
            )
        )

    return tags
