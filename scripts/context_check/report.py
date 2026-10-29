"""Compact markdown / JSON report formatting for the agent."""

from __future__ import annotations

import json
from typing import Any

from .pipeline import ContextReport, PlayerReport


def format_markdown(report: ContextReport) -> str:
    week = report.week if report.week is not None else "?"
    lines: list[str] = [
        f"# Context Check — Week {week}",
        "",
        "Facts and suggested projection haircuts only. Apply as "
        "`yahoo_proj × (1 − suggested_haircut_pct/100)`. Do not invent tags "
        "beyond this report. Haircuts only discount.",
        "",
    ]
    for p in report.players:
        lines.extend(_player_section(p))
    return "\n".join(lines).rstrip() + "\n"


def _player_section(p: PlayerReport) -> list[str]:
    tags = ", ".join(p.tags) if p.tags else "(none)"
    gaps = ", ".join(p.data_gaps) if p.data_gaps else "(none)"
    season = _fmt_num(p.season_ppg)
    last3 = _fmt_num(p.last3_ppg)
    fgb = (
        "yes"
        if p.first_game_back is True
        else ("no" if p.first_game_back is False else "unknown")
    )
    if p.weather is None:
        weather = "unavailable"
    elif p.weather.get("dome"):
        weather = f"dome ({p.weather.get('city') or 'n/a'})"
    else:
        weather = (
            f"{p.weather.get('city') or 'n/a'}: "
            f"wind {p.weather.get('wind_mph')} mph, "
            f"precip {p.weather.get('precip_pct')}%"
        )
    return [
        f"## {p.name} ({p.position}, {p.nfl_team} vs {p.opponent or '?'}) — {p.role}",
        f"- season_ppg: {season}",
        f"- last3_ppg: {last3}",
        f"- first_game_back: {fgb}",
        f"- weather: {weather}",
        f"- tags: {tags}",
        f"- suggested_haircut_pct: {p.suggested_haircut_pct}",
        f"- data_gaps: {gaps}",
        "",
    ]


def _fmt_num(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.2f}"


def format_json(report: ContextReport) -> str:
    return json.dumps(report.to_dict(), indent=2, sort_keys=False) + "\n"


def report_from_dict(data: dict[str, Any]) -> ContextReport:
    """Rebuild a ContextReport from JSON (tests / tooling)."""
    players = [PlayerReport(**row) for row in data.get("players") or []]
    return ContextReport(week=data.get("week"), players=players)
