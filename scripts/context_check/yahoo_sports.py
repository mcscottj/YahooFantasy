"""Fetch / parse Yahoo Sports NFL player game logs for PPG backfill."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from bs4 import BeautifulSoup

from .scoring_rules import GameStatLine, points_for_game
from .stats import PlayerStats

FetchFn = Callable[[str], str]


@dataclass(frozen=True)
class ParsedGameLog:
    weekly_fpts: list[float]


def yahoo_sports_player_url(yahoo_player_id: str) -> str:
    return f"https://sports.yahoo.com/nfl/players/{yahoo_player_id}/"


def parse_game_log_html(html: str, *, position: str) -> Optional[ParsedGameLog]:
    """Parse a Sports-style game log table into weekly fantasy points.

    WR/TE/RB receiving-oriented columns: Yds, Rec, TD (treated as receiving).
    QB tables with Pass Yds / Rush Yds are supported when those headers exist.
    Returns None when no usable rows are found.
    """
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", attrs={"data-testid": "game-log"}) or soup.find("table")
    if table is None:
        return None

    headers = [th.get_text(strip=True) for th in table.find_all("th")]
    if not headers:
        return None
    header_map = {_norm_header(h): i for i, h in enumerate(headers)}

    weekly: list[float] = []
    for row in table.find_all("tr"):
        cells = row.find_all("td")
        if not cells:
            continue
        line = _stat_line_from_cells(cells, header_map, position=position)
        if line is None:
            continue
        weekly.append(points_for_game(line))

    if not weekly:
        return None
    return ParsedGameLog(weekly_fpts=weekly)


def parsed_log_to_player_stats(log: ParsedGameLog) -> PlayerStats:
    points = log.weekly_fpts
    games = len(points)
    season_ppg = sum(points) / games
    last_n = points[-3:] if games >= 3 else points
    return PlayerStats(
        season_ppg=season_ppg,
        last3_ppg=sum(last_n) / len(last_n),
        games_played=games,
        games_in_last3=len(last_n),
    )


def fetch_player_stats_from_sports(
    yahoo_player_id: str,
    *,
    position: str,
    fetch: FetchFn | None = None,
) -> Optional[PlayerStats]:
    """Fetch Sports player page and derive season/last-3 PPG. None on failure."""
    url = yahoo_sports_player_url(yahoo_player_id)
    try:
        html = (fetch or _default_fetch)(url)
    except Exception:
        return None
    parsed = parse_game_log_html(html, position=position)
    if parsed is None:
        return None
    return parsed_log_to_player_stats(parsed)


def _norm_header(h: str) -> str:
    return h.strip().upper().replace(".", "")


def _cell_float(cells: list, idx: int | None) -> float:
    if idx is None or idx >= len(cells):
        return 0.0
    raw = cells[idx].get_text(strip=True).replace(",", "")
    if not raw or raw in {"-", "—", "N/A"}:
        return 0.0
    try:
        return float(raw)
    except ValueError:
        return 0.0


def _stat_line_from_cells(
    cells: list,
    header_map: dict[str, int],
    *,
    position: str,
) -> Optional[GameStatLine]:
    # Skip non-data rows
    if len(cells) < 2:
        return None

    pass_yds_i = _first_key(header_map, ("PASS YDS", "PASSING YDS", "PYDS"))
    pass_td_i = _first_key(header_map, ("PASS TD", "PASSING TD", "PTD"))
    int_i = _first_key(header_map, ("INT", "INTERCEPTIONS"))
    rush_yds_i = _first_key(header_map, ("RUSH YDS", "RUSHING YDS", "RYDS"))
    rush_td_i = _first_key(header_map, ("RUSH TD", "RUSHING TD", "RTD"))
    rec_i = _first_key(header_map, ("REC", "RECEPTIONS"))
    rec_yds_i = _first_key(header_map, ("REC YDS", "RECEIVING YDS"))
    rec_td_i = _first_key(header_map, ("REC TD", "RECEIVING TD"))
    # Generic Yds/TD on WR/TE pages → receiving
    yds_i = header_map.get("YDS")
    td_i = header_map.get("TD")

    pos = position.upper()
    if pass_yds_i is not None or pos == "QB":
        return GameStatLine(
            pass_yds=_cell_float(cells, pass_yds_i),
            pass_td=_cell_float(cells, pass_td_i),
            interceptions=_cell_float(cells, int_i),
            rush_yds=_cell_float(cells, rush_yds_i),
            rush_td=_cell_float(cells, rush_td_i),
            receptions=_cell_float(cells, rec_i),
            rec_yds=_cell_float(cells, rec_yds_i if rec_yds_i is not None else yds_i),
            rec_td=_cell_float(cells, rec_td_i if rec_td_i is not None else td_i),
        )

    # Skill positions: Yds/Rec/TD as receiving (RB may also have Rush cols)
    if rush_yds_i is not None and pos == "RB":
        return GameStatLine(
            rush_yds=_cell_float(cells, rush_yds_i),
            rush_td=_cell_float(cells, rush_td_i if rush_td_i is not None else td_i),
            receptions=_cell_float(cells, rec_i),
            rec_yds=_cell_float(cells, rec_yds_i if rec_yds_i is not None else yds_i),
            rec_td=_cell_float(cells, rec_td_i),
        )

    if yds_i is None and rec_i is None and rec_yds_i is None:
        return None

    return GameStatLine(
        receptions=_cell_float(cells, rec_i),
        rec_yds=_cell_float(cells, rec_yds_i if rec_yds_i is not None else yds_i),
        rec_td=_cell_float(cells, rec_td_i if rec_td_i is not None else td_i),
    )


def _first_key(header_map: dict[str, int], keys: tuple[str, ...]) -> int | None:
    for k in keys:
        if k in header_map:
            return header_map[k]
    return None


def _default_fetch(url: str) -> str:
    import httpx

    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.get(
            url, headers={"User-Agent": "yahoofantasy-context-check/0.1"}
        )
        resp.raise_for_status()
        return resp.text
