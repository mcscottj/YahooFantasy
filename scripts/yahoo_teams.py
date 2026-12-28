#!/usr/bin/env python3
"""List your Yahoo fantasy teams via the API (needs yahoo_login.py run once).

    cd scripts && python3 yahoo_teams.py            # all sports
    cd scripts && python3 yahoo_teams.py nba nfl    # only these game codes
"""

from __future__ import annotations

import sys

from context_check.yahoo_api import YahooApi, list_my_teams, load_credentials


def main(argv: list[str] | None = None) -> int:
    codes = (sys.argv[1:] if argv is None else argv) or None
    teams = list_my_teams(YahooApi(load_credentials()), codes)
    if not teams:
        print("No teams found.")
    for t in teams:
        print(f"{t.game_code:<4} {t.season}  league {t.league_id:<8} team {t.team_id:<3} {t.team_name}  {t.url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
