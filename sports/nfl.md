# Sport config — NFL

| Field | Value |
|-------|--------|
| Sport key | `nfl` |
| Team name | Scotty 2 Hotty |
| League id | `55119` |
| Team id | `4` |
| Yahoo host | `football.fantasysports.yahoo.com` |
| Team URL | https://football.fantasysports.yahoo.com/f1/55119/4 |
| Players / FA URL | https://football.fantasysports.yahoo.com/f1/55119/players |
| Rotowire hub | https://www.rotowire.com/football/ |
| Positions | QB, RB, WR, TE, K, DEF (plus BN, IR on roster) |
| Typical waiver day | Tuesday (before claims process) |
| Automation schedule | Tuesdays and Thursdays 9:00 AM ET (`0 13 * * 2,4` UTC while on EDT) |
| Advice focus | Waivers and IR first; not trade packages |

## Free agent browsing

When fetching FAs, cover each of QB, RB, WR, TE, K, DEF. Prefer available (`FA`) players with strong projected points or rising `% Ros`. Do not stop at the default first page (often QB-heavy).

Example position-filtered starting points (adjust query params if Yahoo’s UI changes):

- https://football.fantasysports.yahoo.com/f1/55119/players?status=A&pos=QB
- https://football.fantasysports.yahoo.com/f1/55119/players?status=A&pos=RB
- https://football.fantasysports.yahoo.com/f1/55119/players?status=A&pos=WR
- https://football.fantasysports.yahoo.com/f1/55119/players?status=A&pos=TE
- https://football.fantasysports.yahoo.com/f1/55119/players?status=A&pos=K
- https://football.fantasysports.yahoo.com/f1/55119/players?status=A&pos=DEF

## Rotowire

From https://www.rotowire.com/football/, open the current week’s public **waiver wire**, **injury/news**, and **rankings / value meter** pieces. Yahoo projections are often Rotowire-powered already — treat articles and news as the extra signal.

## Context check (NFL)

Run after the Yahoo shortlist (roster + top FA targets). See `playbook.md` for the agent step and failure rules.

| Tag | Haircut | Notes |
|-----|---------|--------|
| `first_game_back` | −20% | Returning from injury / absence |
| `season_underperform` | −15% | Season PPG below position floor |
| `cold_last_3` | −10% | Last-3 PPG ≤ 70% of season PPG (min 2 games) |
| `weather_pass_game` | −10% | QB/WR/TE/K; outdoor adverse weather |
| `weather_kick` | −15% | K only; wind ≥20 mph |

- Form combo (`season_underperform` + `cold_last_3`) capped at **25%**; overall stacked haircut capped at **40%**.
- Haircuts only discount; never boost.

### Season PPG floors (`season_underperform`)

| Pos | Floor |
|-----|-------|
| QB | 15 |
| RB | 10 |
| WR | 9 |
| TE | 7 |
| K | 7 |
| DEF | 7 |

### Weather thresholds

- Dome / closed roof → no weather tags.
- Outdoor: wind ≥15 mph **and/or** precip probability ≥50% → `weather_pass_game` (QB/WR/TE/K).
- Outdoor: wind ≥20 mph → `weather_kick` (K).
- Venue is the **home** team stadium (`venue_team` in `players.json`); Open-Meteo forecast at kickoff (no API key).

### Data notes

- Form PPG is preferably **agent-supplied Yahoo fantasy PPG** (`season_ppg`, `last3_ppg`, optional `games_in_last3`) in `players.json`. ESPN is not used for form.
- When last-3 is missing, set `yahoo_player_id` (from `https://sports.yahoo.com/nfl/players/{id}/`). The script fetches that game log and scores weeks with **hardcoded league 55119** rules (half-PPR, etc.) from https://football.fantasysports.yahoo.com/f1/55119/settings — refresh `scoring_rules.py` manually if settings change.
- Season-only (`season_ppg` without last-3): `season_underperform` may apply; `cold_last_3` will not. No usable season PPG after backfill → `data_gaps: stats`, no form tags.
- Computed Sports FPTS may diverge slightly from Yahoo’s official fantasy log when the Sports table omits rare plays (fum/2PC/etc.).
- `first_game_back` still comes from public injury pages (unrelated to PPG).
- Per-player `data_gaps` when a fetch fails; do not invent missing tags.
- Script: `python scripts/context_check.py --players players.json --out context_report.md`. Offline dry-run: add `--offline` (uses `scripts/fixtures/`).
- Automation must have **repo checkout + Python**. If missing, skip the script, note the gap, and do not invent haircuts.

## Sport-specific notes

- Account for bye weeks and IR slots (injured WRs on IR, etc.).
- Kickers and DST are streamable; only recommend a swap when the upgrade is clear.
- Tuesday runs: prioritize waiver claims over Sunday start/sit tinkering.
- Thursday runs: focus on mid-week free-agent / injury updates and anything still actionable before the weekend.
