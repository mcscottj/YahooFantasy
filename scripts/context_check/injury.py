"""Public injury / first-game-back signal from ESPN's league injury page.

ESPN lists one table per team with NAME / POS / EST. RETURN DATE / STATUS /
COMMENT columns. We match the player's own row by full name (and position when
given) and only read that row's comment. Players not listed are healthy → False.

Earlier versions searched the whole page text for the last name and for return
phrases anywhere, which flagged almost every player (e.g. "Love" matched
Jeremiyah Love, and ".* after missing" spanned several teams).
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable, Optional

from bs4 import BeautifulSoup

from .yahoo_fantasy import normalize_name

FetchFn = Callable[[str], str]

# Phrases (within one player's comment) that indicate a return this week.
_FIRST_GAME_BACK_PATTERNS = [
    re.compile(r"first game (back|since)", re.I),
    re.compile(
        r"\b(activated|reinstated)\b.{0,40}\b(injured reserve|IR|PUP|NFI|reserve)\b",
        re.I,
    ),
    re.compile(r"\breturns?\b.{0,60}\bafter missing\b", re.I),
    re.compile(
        r"\b(will|expected to|set to|is going to)\b.{0,30}\b(play|return|suit up)\b"
        r".{0,60}\bafter missing\b",
        re.I,
    ),
    re.compile(r"\bcleared\b.{0,60}\b(will|expected to|set to)\b.{0,20}\bplay\b", re.I),
]

# Phrases that negate a return ("won't play until after the bye").
_NEGATIONS = re.compile(
    r"\b(won't|will not|isn't|is not|not expected to|unlikely to|ruled out)\b", re.I
)

_POSITION_ALIASES = {"K": {"K", "PK"}, "PK": {"K", "PK"}}


@dataclass(frozen=True)
class InjuryRow:
    name: str
    position: str
    status: str
    comment: str


def parse_injury_rows(html: str) -> list[InjuryRow]:
    soup = BeautifulSoup(html, "html.parser")
    rows: list[InjuryRow] = []
    for table in soup.find_all("table"):
        headers = [
            th.get_text(" ", strip=True).upper() for th in table.find_all("th")
        ]
        if "NAME" not in headers or "COMMENT" not in headers:
            continue
        idx = {h: i for i, h in enumerate(headers)}
        for tr in table.find_all("tr"):
            cells = tr.find_all("td")
            if len(cells) < len(headers):
                continue

            def cell(label: str) -> str:
                i = idx.get(label)
                return cells[i].get_text(" ", strip=True) if i is not None else ""

            rows.append(
                InjuryRow(
                    name=cell("NAME"),
                    position=cell("POS"),
                    status=cell("STATUS"),
                    comment=cell("COMMENT"),
                )
            )
    return rows


def comment_implies_first_game_back(comment: str) -> bool:
    for pattern in _FIRST_GAME_BACK_PATTERNS:
        m = pattern.search(comment)
        if m and not _NEGATIONS.search(comment[max(0, m.start() - 40) : m.end()]):
            return True
    return False


def find_player_rows(
    rows: list[InjuryRow], *, player_name: str, position: str | None = None
) -> list[InjuryRow]:
    target = normalize_name(player_name)
    if not target:
        return []
    hits = [r for r in rows if normalize_name(r.name) == target]
    if position and len(hits) > 1:
        allowed = _POSITION_ALIASES.get(position.upper(), {position.upper()})
        hits = [r for r in hits if r.position.upper() in allowed]
    return hits


def parse_first_game_back_html(
    html: str, *, player_name: str, position: str | None = None
) -> bool:
    """True only when this player's own row says they return this week."""
    rows = parse_injury_rows(html)
    hits = find_player_rows(rows, player_name=player_name, position=position)
    return any(comment_implies_first_game_back(r.comment) for r in hits)


def espn_injuries_url() -> str:
    return "https://www.espn.com/nfl/injuries"


def fetch_first_game_back(
    player_name: str,
    *,
    position: str | None = None,
    html: str | None = None,
    fetch: FetchFn | None = None,
    url: str | None = None,
) -> Optional[bool]:
    """Evaluate first-game-back. None on fetch/parse failure (data_gap: injury)."""
    if position and position.upper() in {"DEF", "DST", "D/ST"}:
        return False
    try:
        if html is None:
            target = url or espn_injuries_url()
            html = fetch(target) if fetch else _cached_fetch(target)
    except Exception:
        return None
    if not parse_injury_rows(html):
        return None  # page layout changed / blocked: don't guess
    return parse_first_game_back_html(html, player_name=player_name, position=position)


@lru_cache(maxsize=4)
def _cached_fetch(url: str) -> str:
    """One fetch per run: the ESPN page lists every team."""
    import httpx

    last_exc: Exception | None = None
    for attempt in range(3):
        if attempt:
            time.sleep(2 * attempt)
        try:
            with httpx.Client(timeout=20.0, follow_redirects=True) as client:
                resp = client.get(url, headers={"User-Agent": "Mozilla/5.0"})
                resp.raise_for_status()
                return resp.text
        except Exception as exc:
            last_exc = exc
    raise last_exc or RuntimeError("fetch failed")
