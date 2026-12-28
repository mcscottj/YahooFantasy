"""NBA context check for head-to-head points leagues (pure rules + report).

Per player: games left this Yahoo week (Mon–Sun), back-to-backs, form and
injury tags, a haircut on fantasy points per game (FPG), and a weekly
projection = adjusted FPG × games left. Haircuts only discount, never boost.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional

from .nba_schedule import Game, back_to_backs, normalize_team, team_game_days, yahoo_week_bounds

HAIRCUTS: Dict[str, int] = {
    "first_game_back": 15,  # minutes ramp after an absence
    "minutes_limit": 20,  # announced minutes restriction
    "cold_recent": 10,  # recent FPG well below season FPG
}
OVERALL_CAP_PCT = 35
COLD_RATIO = 0.75
MIN_GAMES_FOR_COLD = 3


@dataclass
class NbaPlayerInput:
    name: str
    position: str
    nba_team: str
    role: str = "roster"  # roster | fa_target
    season_fpg: Optional[float] = None
    recent_fpg: Optional[float] = None
    games_in_recent: Optional[int] = None
    first_game_back: Optional[bool] = None
    minutes_limit: Optional[bool] = None
    yahoo_player_id: Optional[str] = None


@dataclass
class NbaPlayerReport:
    name: str
    position: str
    nba_team: str
    role: str
    season_fpg: Optional[float]
    recent_fpg: Optional[float]
    games_left: Optional[int]
    game_days: List[str]
    back_to_backs: Optional[int]
    tags: List[str] = field(default_factory=list)
    suggested_haircut_pct: int = 0
    adjusted_fpg: Optional[float] = None
    weekly_proj: Optional[float] = None
    data_gaps: List[str] = field(default_factory=list)


@dataclass
class NbaContextReport:
    week_start: str
    week_end: str
    as_of: str
    players: List[NbaPlayerReport]
    team_games_left: Dict[str, int]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _opt_float(row: Dict[str, Any], key: str) -> Optional[float]:
    v = row.get(key)
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _opt_int(row: Dict[str, Any], key: str) -> Optional[int]:
    f = _opt_float(row, key)
    return int(f) if f is not None else None


def _opt_bool(row: Dict[str, Any], key: str) -> Optional[bool]:
    v = row.get(key)
    return v if isinstance(v, bool) else None


def parse_nba_payload(payload: Dict[str, Any]) -> List[NbaPlayerInput]:
    if not isinstance(payload, dict):
        raise ValueError("players.json root must be an object")
    rows = payload.get("players")
    if not isinstance(rows, list) or not rows:
        raise ValueError("players.json must include a non-empty players array")
    players: List[NbaPlayerInput] = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"players[{i}] must be an object")
        if not row.get("name") or not row.get("position") or not row.get("nba_team"):
            raise ValueError(f"players[{i}] requires name, position, and nba_team")
        players.append(
            NbaPlayerInput(
                name=str(row["name"]),
                position=str(row["position"]),
                nba_team=normalize_team(str(row["nba_team"])),
                role=str(row.get("role") or "roster"),
                season_fpg=_opt_float(row, "season_fpg"),
                recent_fpg=_opt_float(row, "recent_fpg"),
                games_in_recent=_opt_int(row, "games_in_recent"),
                first_game_back=_opt_bool(row, "first_game_back"),
                minutes_limit=_opt_bool(row, "minutes_limit"),
                yahoo_player_id=str(row["yahoo_player_id"]) if row.get("yahoo_player_id") else None,
            )
        )
    return players


def suggest_tags(p: NbaPlayerInput) -> List[str]:
    tags: List[str] = []
    if p.first_game_back is True:
        tags.append("first_game_back")
    if p.minutes_limit is True:
        tags.append("minutes_limit")
    games = p.games_in_recent if p.games_in_recent is not None else 0
    if (
        p.season_fpg is not None
        and p.recent_fpg is not None
        and p.season_fpg > 0
        and games >= MIN_GAMES_FOR_COLD
        and p.recent_fpg <= p.season_fpg * COLD_RATIO
    ):
        tags.append("cold_recent")
    return tags


def haircut_pct(tags: List[str]) -> int:
    return min(sum(HAIRCUTS.get(t, 0) for t in dict.fromkeys(tags)), OVERALL_CAP_PCT)


def evaluate(
    p: NbaPlayerInput, games: Optional[List[Game]], as_of: date, week_end: date
) -> NbaPlayerReport:
    gaps: List[str] = []
    if p.season_fpg is None:
        gaps.append("stats")
    days: List[date] = []
    games_left: Optional[int] = None
    b2b: Optional[int] = None
    if games is None:
        gaps.append("schedule")
    else:
        days = [d for d in team_game_days(games, p.nba_team) if as_of <= d <= week_end]
        games_left = len(days)
        b2b = back_to_backs(days)
    tags = suggest_tags(p)
    pct = haircut_pct(tags)
    adjusted = round(p.season_fpg * (1 - pct / 100), 1) if p.season_fpg is not None else None
    weekly = round(adjusted * games_left, 1) if adjusted is not None and games_left is not None else None
    return NbaPlayerReport(
        name=p.name,
        position=p.position,
        nba_team=p.nba_team,
        role=p.role,
        season_fpg=p.season_fpg,
        recent_fpg=p.recent_fpg,
        games_left=games_left,
        game_days=[d.strftime("%a") for d in days],
        back_to_backs=b2b,
        tags=tags,
        suggested_haircut_pct=pct,
        adjusted_fpg=adjusted,
        weekly_proj=weekly,
        data_gaps=gaps,
    )


def run_nba_check(payload: Dict[str, Any], games: Optional[List[Game]], as_of: date) -> NbaContextReport:
    players = parse_nba_payload(payload)
    week_start, week_end = yahoo_week_bounds(as_of)
    reports = [evaluate(p, games, as_of, week_end) for p in players]
    team_left: Dict[str, int] = {}
    if games is not None:
        teams = {t for g in games for t in (g.home, g.away)}
        for t in sorted(teams):
            team_left[t] = len([d for d in team_game_days(games, t) if as_of <= d <= week_end])
    return NbaContextReport(
        week_start=week_start.isoformat(),
        week_end=week_end.isoformat(),
        as_of=as_of.isoformat(),
        players=reports,
        team_games_left=team_left,
    )


def _num(v: Optional[float]) -> str:
    return "n/a" if v is None else f"{v:.1f}"


def format_markdown(r: NbaContextReport) -> str:
    lines = [
        f"# NBA Context Check — week {r.week_start} to {r.week_end} (as of {r.as_of})",
        "",
        "H2H points: weekly value ≈ adjusted FPG × games left. Haircuts only discount. "
        "Do not invent tags beyond this report.",
        "",
    ]
    for role, title in (("roster", "Roster"), ("fa_target", "Free-agent targets")):
        rows = [p for p in r.players if p.role == role]
        if not rows:
            continue
        rows.sort(key=lambda p: (p.weekly_proj is None, -(p.weekly_proj or 0)))
        lines += [
            f"## {title}",
            "",
            "| Player | Pos | Team | Games left | B2B | Season FPG | Recent FPG | Tags | Haircut | Adj FPG | Week proj | Gaps |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for p in rows:
            games = "n/a" if p.games_left is None else f"{p.games_left} ({' '.join(p.game_days) or '—'})"
            lines.append(
                f"| {p.name} | {p.position} | {p.nba_team} | {games} | "
                f"{'n/a' if p.back_to_backs is None else p.back_to_backs} | {_num(p.season_fpg)} | "
                f"{_num(p.recent_fpg)} | {', '.join(p.tags) or '—'} | {p.suggested_haircut_pct}% | "
                f"{_num(p.adjusted_fpg)} | {_num(p.weekly_proj)} | {', '.join(p.data_gaps) or '—'} |"
            )
        lines.append("")
    if r.team_games_left:
        by_count: Dict[int, List[str]] = {}
        for t, n in r.team_games_left.items():
            by_count.setdefault(n, []).append(t)
        lines += ["## Games left by team (streaming)", ""]
        for n in sorted(by_count, reverse=True):
            lines.append(f"- **{n}**: {', '.join(sorted(by_count[n]))}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def format_json(r: NbaContextReport) -> str:
    return json.dumps(r.to_dict(), indent=2) + "\n"
