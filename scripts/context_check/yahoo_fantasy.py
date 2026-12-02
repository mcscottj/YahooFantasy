"""Backfill form PPG from Yahoo Fantasy league stat views (league scoring).

Why this source: Yahoo Fantasy's players pages report "Fan Pts" and "GP" already
scored with the league's own settings, for the whole season (stat1=S_S_{season})
and for the last 4 weeks (stat1=S_L4W). The Yahoo Sports player pages only carry
a 3-game preview with a single stat group (QBs have no rushing, RBs no
receiving), which produced impossible season numbers and false cold tags.

"Recent form" here is the **last 4 weeks** (Yahoo has no last-3 view). It feeds
the `last3_ppg` / `games_in_last3` fields so `cold_last_3` keeps working.
"""

from __future__ import annotations

import re
import time
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Callable, Iterable, Optional

from bs4 import BeautifulSoup

from .stats import PlayerStats

FetchFn = Callable[[str], str]

BASE = "https://football.fantasysports.yahoo.com/f1"
PAGE_SIZE = 25
MAX_PAGES_PER_POSITION = 4  # 100 players per position per view
RECENT_VIEW = "S_L4W"

_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


@dataclass(frozen=True)
class FantasyRow:
    player_id: str
    name: str
    games: Optional[int]
    fan_pts: Optional[float]


@dataclass(frozen=True)
class PlayerKey:
    name: str
    position: str
    role: str = "roster"
    yahoo_player_id: Optional[str] = None


def default_season(today: date | None = None) -> int:
    """NFL season year: Jan–Jul belongs to the previous season."""
    d = today or date.today()
    return d.year if d.month >= 8 else d.year - 1


def normalize_name(name: str) -> str:
    text = unicodedata.normalize("NFKD", name)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9 ]", " ", text.lower())
    parts = [p for p in text.split() if p not in _SUFFIXES]
    return " ".join(parts)


def players_url(
    league_id: str,
    *,
    status: str,
    pos: str,
    view: str,
    offset: int = 0,
) -> str:
    url = f"{BASE}/{league_id}/players?status={status}&pos={pos}&stat1={view}"
    if offset:
        url += f"&count={offset}"
    return url


def parse_players_page(html: str) -> list[FantasyRow]:
    """Parse one Yahoo Fantasy players table into rows keyed by Yahoo id."""
    soup = BeautifulSoup(html, "html.parser")
    for table in soup.find_all("table"):
        header_idx = _find_header_indexes(table)
        if header_idx is None:
            continue
        gp_i, pts_i = header_idx
        rows: list[FantasyRow] = []
        for tr in table.find_all("tr"):
            cells = tr.find_all("td")
            if len(cells) <= max(gp_i, pts_i):
                continue
            link = tr.find("a", attrs={"data-ys-playerid": True, "title": True})
            if link is None:
                continue
            rows.append(
                FantasyRow(
                    player_id=str(link["data-ys-playerid"]),
                    name=str(link["title"]),
                    games=_parse_int(cells[gp_i].get_text(strip=True)),
                    fan_pts=_parse_float(cells[pts_i].get_text(strip=True)),
                )
            )
        return rows
    return []


def _find_header_indexes(table) -> Optional[tuple[int, int]]:
    for tr in table.find_all("tr"):
        labels = [
            c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])
        ]
        gp_i = pts_i = None
        for i, label in enumerate(labels):
            norm = label.replace("*", "").strip().upper()
            if norm == "GP":
                gp_i = i
            elif norm.startswith("FAN PTS"):
                pts_i = i
        if gp_i is not None and pts_i is not None:
            return gp_i, pts_i
    return None


def _parse_int(raw: str) -> Optional[int]:
    raw = raw.replace(",", "").strip()
    if not raw or raw in {"-", "—"}:
        return None
    try:
        return int(float(raw))
    except ValueError:
        return None


def _parse_float(raw: str) -> Optional[float]:
    raw = raw.replace(",", "").strip()
    if not raw or raw in {"-", "—"}:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _ppg(row: Optional[FantasyRow]) -> tuple[Optional[float], int]:
    if row is None or row.fan_pts is None or not row.games:
        return None, 0
    return row.fan_pts / row.games, row.games


class FantasyStatsSource:
    """Fetches and caches league stat pages; looks up players by id or name."""

    def __init__(
        self,
        *,
        league_id: str,
        team_id: Optional[str],
        season: int,
        fetch: FetchFn | None = None,
    ) -> None:
        self.league_id = str(league_id)
        self.team_id = str(team_id) if team_id else None
        self.season = season
        self._fetch = fetch or _default_fetch
        self._pages: dict[str, list[FantasyRow]] = {}

    @property
    def season_view(self) -> str:
        return f"S_S_{self.season}"

    def _page(self, url: str) -> list[FantasyRow]:
        if url not in self._pages:
            try:
                self._pages[url] = parse_players_page(self._fetch(url))
            except Exception:
                self._pages[url] = []
        return self._pages[url]

    def _find(self, key: PlayerKey, view: str) -> Optional[FantasyRow]:
        for url in self._candidate_urls(key, view):
            rows = self._page(url)
            hit = _match(rows, key)
            if hit is not None:
                return hit
            if not rows:
                break  # empty / failed page: stop paging this list
        return None

    def _candidate_urls(self, key: PlayerKey, view: str) -> Iterable[str]:
        pos = _yahoo_pos(key.position)
        if key.role == "roster" and self.team_id:
            yield players_url(
                self.league_id, status=self.team_id, pos="ALL", view=view
            )
        status = "A" if key.role != "roster" else "ALL"
        for page in range(MAX_PAGES_PER_POSITION):
            yield players_url(
                self.league_id,
                status=status,
                pos=pos,
                view=view,
                offset=page * PAGE_SIZE,
            )

    def stats_for(self, key: PlayerKey) -> Optional[PlayerStats]:
        season_row = self._find(key, self.season_view)
        season_ppg, season_games = _ppg(season_row)
        if season_ppg is None:
            return None
        recent_row = self._find(key, RECENT_VIEW)
        recent_ppg, recent_games = _ppg(recent_row)
        if recent_ppg is None:
            # Played no games in the window: report season-only.
            recent_ppg, recent_games = season_ppg, 0
        return PlayerStats(
            season_ppg=season_ppg,
            last3_ppg=recent_ppg,
            games_played=season_games,
            games_in_last3=recent_games,
        )


def _yahoo_pos(position: str) -> str:
    pos = position.upper()
    return {"DST": "DEF", "D/ST": "DEF", "PK": "K"}.get(pos, pos)


def _match(rows: list[FantasyRow], key: PlayerKey) -> Optional[FantasyRow]:
    if key.yahoo_player_id:
        for row in rows:
            if row.player_id == str(key.yahoo_player_id):
                return row
        return None
    target = normalize_name(key.name)
    hits = [r for r in rows if normalize_name(r.name) == target]
    return hits[0] if len(hits) == 1 else None


def _default_fetch(url: str) -> str:
    import httpx

    last_exc: Exception | None = None
    for attempt in range(3):
        if attempt:
            time.sleep(2 * attempt)
        else:
            time.sleep(0.5)  # be polite: Yahoo rate-limits bursts
        try:
            with httpx.Client(timeout=20.0, follow_redirects=True) as client:
                resp = client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code in (429, 999) or resp.status_code >= 500:
                last_exc = RuntimeError(f"HTTP {resp.status_code}")
                continue
            resp.raise_for_status()
            return resp.text
        except Exception as exc:  # network blip: retry
            last_exc = exc
    raise last_exc or RuntimeError("fetch failed")
