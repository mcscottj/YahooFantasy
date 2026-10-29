"""Public injury / first-game-back signal fetchers."""

from __future__ import annotations

import re
from typing import Callable, Optional

from bs4 import BeautifulSoup

FetchFn = Callable[[str], str]

# Phrases that indicate a return from absence / IR this week.
_FIRST_GAME_BACK_PATTERNS = [
    re.compile(r"first game back", re.I),
    re.compile(r"first game since", re.I),
    re.compile(r"returns? (this|sunday|monday|thursday) .* after missing", re.I),
    re.compile(r"cleared .* (will|expected to) play", re.I),
]


def parse_first_game_back_html(html: str, *, player_name: str) -> bool:
    """Return True when page text for this player implies first game back.

    Conservative: requires the player name (or last name) near return language.
    Does not invent a positive signal from a blank/unrelated page.
    """
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)
    if not _player_mentioned(text, player_name):
        return False
    return any(p.search(text) for p in _FIRST_GAME_BACK_PATTERNS)


def _player_mentioned(text: str, player_name: str) -> bool:
    name = player_name.strip()
    if not name:
        return False
    if re.search(re.escape(name), text, re.I):
        return True
    parts = name.split()
    if len(parts) >= 2:
        last = parts[-1]
        return bool(re.search(rf"\b{re.escape(last)}\b", text, re.I))
    return False


def espn_injuries_url() -> str:
    return "https://www.espn.com/nfl/injuries"


def fetch_first_game_back(
    player_name: str,
    *,
    html: str | None = None,
    fetch: FetchFn | None = None,
    url: str | None = None,
) -> Optional[bool]:
    """Fetch injury context and evaluate first-game-back.

    Returns None on fetch failure (caller should set data_gap for injury).
    """
    try:
        if html is None:
            target = url or espn_injuries_url()
            html = (fetch or _default_fetch)(target)
    except Exception:
        return None
    return parse_first_game_back_html(html, player_name=player_name)


def _default_fetch(url: str) -> str:
    import httpx

    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.get(url, headers={"User-Agent": "yahoofantasy-context-check/0.1"})
        resp.raise_for_status()
        return resp.text
