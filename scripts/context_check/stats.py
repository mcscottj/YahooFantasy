"""Public season / recent fantasy PPG fetchers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from bs4 import BeautifulSoup

FetchFn = Callable[[str], str]


@dataclass(frozen=True)
class PlayerStats:
    season_ppg: float
    last3_ppg: float
    games_played: int
    games_in_last3: int


def parse_player_stats_html(html: str) -> Optional[PlayerStats]:
    """Parse game-log fantasy points from a public ESPN-style stats page.

    Looks for a table with an FPTS column and weekly rows. Returns None when no
    usable game log is present (caller should emit data_gap).
    """
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", attrs={"data-testid": "game-log"}) or soup.find("table")
    if table is None:
        return None

    headers = [th.get_text(strip=True).upper() for th in table.find_all("th")]
    if not headers:
        return None

    try:
        fpts_idx = headers.index("FPTS")
    except ValueError:
        return None

    points: list[float] = []
    for row in table.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) <= fpts_idx:
            continue
        raw = cells[fpts_idx].get_text(strip=True)
        try:
            points.append(float(raw))
        except ValueError:
            continue

    if not points:
        return None

    games = len(points)
    season_ppg = sum(points) / games
    last_n = points[-3:] if games >= 3 else points
    last3_ppg = sum(last_n) / len(last_n)
    return PlayerStats(
        season_ppg=season_ppg,
        last3_ppg=last3_ppg,
        games_played=games,
        games_in_last3=len(last_n),
    )


def espn_player_stats_url(espn_player_id: str) -> str:
    """Build a public ESPN fantasy game-log style URL (approximation)."""
    return (
        f"https://www.espn.com/nfl/player/gamelog/_/id/{espn_player_id}"
    )


def fetch_player_stats(
    espn_player_id: str,
    *,
    fetch: FetchFn | None = None,
) -> Optional[PlayerStats]:
    """Fetch and parse player stats. Returns None on failure (data_gap)."""
    url = espn_player_stats_url(espn_player_id)
    try:
        html = (fetch or _default_fetch)(url)
    except Exception:
        return None
    return parse_player_stats_html(html)


def _default_fetch(url: str) -> str:
    import httpx

    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.get(url, headers={"User-Agent": "yahoofantasy-context-check/0.1"})
        resp.raise_for_status()
        return resp.text
