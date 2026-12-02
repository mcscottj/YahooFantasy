"""Orchestrate stats / injury / weather → tags + haircuts per player."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Optional

import inspect

from .injury import fetch_first_game_back
from .scoring import FormInputs, apply_haircuts, suggest_tags
from .stats import PlayerStats
from .weather import WeatherSnapshot, weather_for_game
from .yahoo_fantasy import FantasyStatsSource, PlayerKey, default_season

# Injury fetchers may take (name) or (name, position).
InjuryFetcher = Callable[..., Optional[bool]]
WeatherFetcher = Callable[[str, str], Optional[WeatherSnapshot]]
FantasyStatsFetcher = Callable[[PlayerKey], Optional[PlayerStats]]

DEFAULT_LEAGUE_ID = "55119"  # scoring_rules.py is hardcoded to this league


@dataclass
class PlayerInput:
    name: str
    position: str
    nfl_team: str
    opponent: str = ""
    role: str = "roster"
    venue_team: str | None = None
    kickoff_iso: str | None = None
    season_ppg: float | None = None
    last3_ppg: float | None = None
    games_in_last3: int | None = None
    yahoo_player_id: str | None = None


@dataclass
class PlayerReport:
    name: str
    position: str
    nfl_team: str
    opponent: str
    role: str
    season_ppg: float | None = None
    last3_ppg: float | None = None
    first_game_back: bool | None = None
    weather: dict[str, Any] | None = None
    tags: list[str] = field(default_factory=list)
    suggested_haircut_pct: int = 0
    data_gaps: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ContextReport:
    week: int | None
    players: list[PlayerReport]

    def to_dict(self) -> dict[str, Any]:
        return {
            "week": self.week,
            "players": [p.to_dict() for p in self.players],
        }


def _optional_float(row: dict, key: str) -> float | None:
    """Parse a float; return None when missing, unparseable, bool, or non-finite."""
    value = row.get(key)
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(result):
        return None
    return result


def _optional_int(row: dict, key: str) -> int | None:
    """Parse an int; return None when missing, unparseable, bool, or non-finite."""
    value = row.get(key)
    if value is None or isinstance(value, bool):
        return None
    try:
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def parse_players_payload(payload: dict[str, Any]) -> tuple[int | None, str | None, list[PlayerInput]]:
    """Parse players.json. Raises ValueError on bad shape."""
    if not isinstance(payload, dict):
        raise ValueError("players.json root must be an object")
    players_raw = payload.get("players")
    if not isinstance(players_raw, list) or not players_raw:
        raise ValueError("players.json must include a non-empty players array")

    week = payload.get("week")
    if week is not None and not isinstance(week, int):
        raise ValueError("week must be an integer when present")

    default_kickoff = payload.get("kickoff_iso")
    if default_kickoff is not None and not isinstance(default_kickoff, str):
        raise ValueError("kickoff_iso must be a string when present")

    players: list[PlayerInput] = []
    for i, row in enumerate(players_raw):
        if not isinstance(row, dict):
            raise ValueError(f"players[{i}] must be an object")
        name = row.get("name")
        position = row.get("position")
        nfl_team = row.get("nfl_team")
        if not name or not position or not nfl_team:
            raise ValueError(
                f"players[{i}] requires name, position, and nfl_team"
            )
        kickoff = row.get("kickoff_iso") or default_kickoff
        players.append(
            PlayerInput(
                name=str(name),
                position=str(position),
                nfl_team=str(nfl_team),
                opponent=str(row.get("opponent") or ""),
                role=str(row.get("role") or "roster"),
                venue_team=(
                    str(row["venue_team"])
                    if row.get("venue_team")
                    else None
                ),
                kickoff_iso=str(kickoff) if kickoff else None,
                season_ppg=_optional_float(row, "season_ppg"),
                last3_ppg=_optional_float(row, "last3_ppg"),
                games_in_last3=_optional_int(row, "games_in_last3"),
                yahoo_player_id=(
                    str(row["yahoo_player_id"])
                    if row.get("yahoo_player_id")
                    else None
                ),
            )
        )
    return week if isinstance(week, int) else None, default_kickoff, players


def evaluate_player(
    player: PlayerInput,
    *,
    fetch_injury: InjuryFetcher | None = None,
    fetch_weather: WeatherFetcher | None = None,
    fetch_fantasy_stats: FantasyStatsFetcher | None = None,
) -> PlayerReport:
    """Gather facts for one player and compute tags + suggested haircut."""
    data_gaps: list[str] = []

    season_ppg = (
        float(player.season_ppg) if player.season_ppg is not None else None
    )
    last3_ppg = float(player.last3_ppg) if player.last3_ppg is not None else None
    games_in_last3 = player.games_in_last3

    # Backfill missing PPG from Yahoo Fantasy league stat views (league scoring).
    # Recent form there is the last 4 weeks (Yahoo has no last-3 view).
    if (season_ppg is None or last3_ppg is None) and fetch_fantasy_stats:
        key = PlayerKey(
            name=player.name,
            position=player.position,
            role=player.role,
            yahoo_player_id=player.yahoo_player_id,
        )
        try:
            fetched = fetch_fantasy_stats(key)
        except Exception:
            fetched = None
        if fetched is not None:
            if season_ppg is None:
                season_ppg = fetched.season_ppg
            if last3_ppg is None:
                last3_ppg = fetched.last3_ppg
                if games_in_last3 is None:
                    games_in_last3 = fetched.games_in_last3

    form = None
    if season_ppg is not None and last3_ppg is not None:
        games = games_in_last3 if games_in_last3 is not None else 3
        form = FormInputs(
            position=player.position,
            season_ppg=season_ppg,
            last3_ppg=last3_ppg,
            games_in_last3=games,
        )
    elif season_ppg is not None:
        # Season-only: allow season_underperform; suppress cold_last_3.
        form = FormInputs(
            position=player.position,
            season_ppg=season_ppg,
            last3_ppg=season_ppg,
            games_in_last3=0,
        )
    else:
        data_gaps.append("stats")

    injury_fetcher = fetch_injury or (
        lambda name, position=None: fetch_first_game_back(name, position=position)
    )
    try:
        if _accepts_two_args(injury_fetcher):
            first_game_back = injury_fetcher(player.name, player.position)
        else:
            first_game_back = injury_fetcher(player.name)
    except Exception:
        first_game_back = None
    if first_game_back is None:
        data_gaps.append("injury")

    venue = (player.venue_team or player.nfl_team).upper()
    weather: Optional[WeatherSnapshot] = None
    weather_ok = False
    if player.kickoff_iso:
        wfetcher = fetch_weather or (
            lambda team, kickoff: weather_for_game(
                nfl_team=team, kickoff_iso=kickoff
            )
        )
        try:
            weather = wfetcher(venue, player.kickoff_iso)
        except Exception:
            weather = None
        if weather is None:
            data_gaps.append("weather")
        else:
            weather_ok = True
    else:
        # Dome venues still resolve without kickoff via a direct stadium check.
        from .stadiums import get_stadium

        stadium = get_stadium(venue)
        if stadium is not None and stadium["dome"]:
            weather = WeatherSnapshot(
                wind_mph=0.0,
                precip_pct=0.0,
                dome=True,
                city=stadium["city"],
            )
            weather_ok = True
        else:
            data_gaps.append("weather")

    tags = suggest_tags(
        form=form,
        first_game_back=first_game_back if first_game_back is not None else None,
        dome=weather.dome if weather_ok and weather is not None else True,
        wind_mph=weather.wind_mph if weather_ok and weather is not None else 0.0,
        precip_pct=(
            weather.precip_pct if weather_ok and weather is not None else 0.0
        ),
        data_gap=False,
        position=player.position,
    )
    haircut = apply_haircuts(tags)

    weather_summary = None
    if weather_ok and weather is not None:
        weather_summary = {
            "city": weather.city,
            "dome": weather.dome,
            "wind_mph": weather.wind_mph,
            "precip_pct": weather.precip_pct,
        }

    return PlayerReport(
        name=player.name,
        position=player.position,
        nfl_team=player.nfl_team,
        opponent=player.opponent,
        role=player.role,
        season_ppg=season_ppg,
        last3_ppg=last3_ppg,
        first_game_back=first_game_back,
        weather=weather_summary,
        tags=haircut.tags,
        suggested_haircut_pct=haircut.suggested_haircut_pct,
        data_gaps=data_gaps,
    )


def _accepts_two_args(fn: Callable[..., Any]) -> bool:
    try:
        params = list(inspect.signature(fn).parameters.values())
    except (TypeError, ValueError):
        return False
    if any(p.kind is p.VAR_POSITIONAL for p in params):
        return True
    positional = [
        p for p in params if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
    ]
    return len(positional) >= 2


def default_fantasy_fetcher(payload: dict[str, Any]) -> FantasyStatsFetcher:
    """Live Yahoo Fantasy backfill, configured from players.json.

    Optional top-level keys: league_id (default 55119), team_id (your team
    number, e.g. 4 — lets roster players resolve from one page), season.
    """
    season = payload.get("season")
    source = FantasyStatsSource(
        league_id=str(payload.get("league_id") or DEFAULT_LEAGUE_ID),
        team_id=(str(payload["team_id"]) if payload.get("team_id") else None),
        season=int(season) if isinstance(season, int) else default_season(),
    )
    return source.stats_for


def run_context_check(
    payload: dict[str, Any],
    *,
    fetch_injury: InjuryFetcher | None = None,
    fetch_weather: WeatherFetcher | None = None,
    fetch_fantasy_stats: FantasyStatsFetcher | None = None,
) -> ContextReport:
    """Run the check. Pass fetch_fantasy_stats to enable PPG backfill
    (the CLI wires the live Yahoo Fantasy source unless --offline)."""
    week, _default_kickoff, players = parse_players_payload(payload)
    reports = [
        evaluate_player(
            p,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
            fetch_fantasy_stats=fetch_fantasy_stats,
        )
        for p in players
    ]
    return ContextReport(week=week, players=reports)
