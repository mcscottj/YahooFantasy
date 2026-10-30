"""Hardcoded Yahoo Fantasy league 55119 scoring (Memorial Football League).

Source: https://football.fantasysports.yahoo.com/f1/55119/settings
Refresh manually if the commissioner changes rules — do not scrape every run.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GameStatLine:
    """Box-score style counting stats for one game (offense-focused)."""

    pass_yds: float = 0.0
    pass_td: float = 0.0
    interceptions: float = 0.0
    rush_yds: float = 0.0
    rush_td: float = 0.0
    receptions: float = 0.0
    rec_yds: float = 0.0
    rec_td: float = 0.0
    return_td: float = 0.0
    two_pt: float = 0.0
    fumbles_lost: float = 0.0
    off_fum_ret_td: float = 0.0


# Offense (league values)
PASS_YARDS_PER_POINT = 25.0
PASS_TD = 4.0
INTERCEPTION = -1.0
RUSH_YARDS_PER_POINT = 10.0
RUSH_TD = 6.0
RECEPTION = 0.5
REC_YARDS_PER_POINT = 10.0
REC_TD = 6.0
RETURN_TD = 6.0
TWO_PT = 2.0
FUMBLE_LOST = -2.0
OFF_FUM_RET_TD = 6.0


def points_for_game(line: GameStatLine) -> float:
    """Fantasy points for one game under league 55119 offense rules."""
    pts = 0.0
    pts += line.pass_yds / PASS_YARDS_PER_POINT
    pts += line.pass_td * PASS_TD
    pts += line.interceptions * INTERCEPTION
    pts += line.rush_yds / RUSH_YARDS_PER_POINT
    pts += line.rush_td * RUSH_TD
    pts += line.receptions * RECEPTION
    pts += line.rec_yds / REC_YARDS_PER_POINT
    pts += line.rec_td * REC_TD
    pts += line.return_td * RETURN_TD
    pts += line.two_pt * TWO_PT
    pts += line.fumbles_lost * FUMBLE_LOST
    pts += line.off_fum_ret_td * OFF_FUM_RET_TD
    return pts
