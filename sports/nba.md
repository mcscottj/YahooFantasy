# Sport config — NBA

| Field | Value |
|-------|--------|
| Sport key | `nba` |
| Scoring | **Head-to-head points** (weekly matchups, Mon–Sun) |
| Team name | `TODO` |
| League id | `TODO_LEAGUE_ID` |
| Team id | `TODO_TEAM_ID` |
| Yahoo host | `basketball.fantasysports.yahoo.com` |
| Team URL | https://basketball.fantasysports.yahoo.com/nba/TODO_LEAGUE_ID/TODO_TEAM_ID |
| Players / FA URL | https://basketball.fantasysports.yahoo.com/nba/TODO_LEAGUE_ID/players |
| League privacy | **Private** — anonymous page fetches fail; data must come from the Yahoo Fantasy API (see below) |
| Rotowire hub | https://www.rotowire.com/basketball/ |
| Positions | PG, SG, G, SF, PF, F, C, UTIL (plus BN, IL / IL+ on roster) |
| Lineups | Daily (Yahoo locks per game) |
| Automation schedule | Mon / Wed / Fri 9:00 AM ET (`0 14 * * 1,3,5` UTC while on EST) |
| Advice focus | Adds/drops and streaming for games volume; IL moves; lineup gaps. Not trade packages. |

Fill the `TODO` values from `cd scripts && python3 yahoo_teams.py nba` once the Yahoo app is approved for Fantasy Sports.

## Data access (private league)

The league is private, so Yahoo pages can't be read without a sign-in. Use the Yahoo Fantasy API (`scripts/context_check/yahoo_api.py`, OAuth set up by `scripts/yahoo_login.py`; cloud runs need `YAHOO_CLIENT_ID`, `YAHOO_CLIENT_SECRET`, `YAHOO_REFRESH_TOKEN`).

**Status:** blocked until Yahoo approves the app for Fantasy Sports data (https://sports.yahoo.com/developer/access/). Until then, the run cannot see the roster or free agents: say so in the report and **do not guess** the roster.

## How H2H points changes evaluation

- **Weekly value ≈ fantasy points per game (FPG) × games left this week.** A 4-game player usually beats a slightly better 3-game player. Use the context check's `Week proj` column, not FPG alone.
- **Streaming:** late in the week, prefer free agents whose teams still have games (see "Games left by team"). Stay within the league's weekly add limit; check it in league settings.
- **Daily lineups:** flag days where the manager has more active players than lineup slots (bench points are lost) or open slots with no game.
- **Back-to-backs:** informational only (no haircut). Note stars on the second night as rest risks if Rotowire says so.
- **IL:** players listed OUT long-term belong in IL / IL+ to free a roster spot.

## Free agent browsing

Cover each of PG, SG, SF, PF, C. Prefer available (`FA`) players with high FPG over the last 2 weeks and rising % rostered. Do not stop at the default first page.

## Rotowire

From https://www.rotowire.com/basketball/, open the current public **injury report / news**, **lineups** (starting lineups, minutes restrictions), and **waiver / streaming** articles. Skip paywalled pages and note that you skipped them.

## Context check (NBA)

Run `python scripts/nba_context_check.py --players players.json --out context_report.md` after building the shortlist (roster + top FA targets). It fetches the NBA week schedule from ESPN's public scoreboard.

`players.json` fields: optional top-level `as_of` (YYYY-MM-DD, default today); per player `name`, `position`, `nba_team`, `role` (`roster` | `fa_target`), `season_fpg`, `recent_fpg` (last 2 weeks or last 5 games), `games_in_recent`, and `first_game_back` / `minutes_limit` (true only when Yahoo or Rotowire says so). Optional `yahoo_player_id`.

| Tag | Haircut | Notes |
|-----|---------|--------|
| `first_game_back` | −15% | First game back from an absence (minutes ramp) |
| `minutes_limit` | −20% | Announced minutes restriction |
| `cold_recent` | −10% | Recent FPG ≤ 75% of season FPG (min 3 recent games) |

- Overall stacked haircut capped at **35%**. Haircuts only discount; never boost.
- `data_gaps`: `stats` (no season FPG) and `schedule` (ESPN unavailable: weekly projection is n/a).
