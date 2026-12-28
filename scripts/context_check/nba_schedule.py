"""NBA weekly schedule from ESPN's public scoreboard JSON (one request per day).

Yahoo H2H fantasy basketball weeks run Monday–Sunday, and in a points league
the number of games a player's team plays that week drives most of his value.
cdn.nba.com refuses scripted requests, so ESPN's scoreboard is the source.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={ymd}"

# day -> scoreboard JSON
DayFetchFn = Callable[[date], Dict[str, Any]]

# ESPN / Yahoo / NBA spellings -> one canonical code.
_ALIASES = {
    "GS": "GSW", "GSW": "GSW", "GOLDEN STATE": "GSW",
    "NY": "NYK", "NYK": "NYK",
    "NO": "NOP", "NOP": "NOP", "NOR": "NOP",
    "SA": "SAS", "SAS": "SAS",
    "UTAH": "UTA", "UTA": "UTA",
    "WSH": "WAS", "WAS": "WAS",
    "PHX": "PHX", "PHO": "PHX",
    "BKN": "BKN", "BRK": "BKN", "BK": "BKN",
    "CHA": "CHA", "CHO": "CHA",
}


def normalize_team(code: str) -> str:
    key = code.strip().upper()
    return _ALIASES.get(key, key)


@dataclass(frozen=True)
class Game:
    day: date
    home: str
    away: str


def yahoo_week_bounds(d: date) -> Tuple[date, date]:
    """Monday..Sunday containing d."""
    start = d - timedelta(days=d.weekday())
    return start, start + timedelta(days=6)


def parse_scoreboard(data: Dict[str, Any], day: date) -> List[Game]:
    games: List[Game] = []
    for event in data.get("events") or []:
        comps = event.get("competitions") or []
        if not comps:
            continue
        home = away = None
        for c in comps[0].get("competitors") or []:
            abbr = normalize_team(str((c.get("team") or {}).get("abbreviation", "")))
            if c.get("homeAway") == "home":
                home = abbr
            elif c.get("homeAway") == "away":
                away = abbr
        if home and away:
            games.append(Game(day=day, home=home, away=away))
    return games


def _default_day_fetch(day: date) -> Dict[str, Any]:
    import httpx

    url = SCOREBOARD_URL.format(ymd=day.strftime("%Y%m%d"))
    last_exc: Optional[Exception] = None
    for attempt in range(3):
        if attempt:
            time.sleep(2 * attempt)
        try:
            resp = httpx.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20.0)
            if resp.status_code >= 500 or resp.status_code == 429:
                last_exc = RuntimeError(f"HTTP {resp.status_code}")
                continue
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_exc = exc
    raise last_exc or RuntimeError("scoreboard fetch failed")


def fetch_games(start: date, end: date, fetch_day: Optional[DayFetchFn] = None) -> List[Game]:
    """All games from start to end inclusive. Raises if any day fails."""
    fetch_day = fetch_day or _default_day_fetch
    games: List[Game] = []
    d = start
    while d <= end:
        games.extend(parse_scoreboard(fetch_day(d), d))
        d += timedelta(days=1)
    return games


def team_game_days(games: Iterable[Game], team: str) -> List[date]:
    t = normalize_team(team)
    return sorted({g.day for g in games if t in (g.home, g.away)})


def back_to_backs(days: List[date]) -> int:
    """Number of games played on the day right after another game."""
    ordered = sorted(days)
    return sum(1 for a, b in zip(ordered, ordered[1:]) if (b - a).days == 1)
