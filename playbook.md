# Yahoo Fantasy Advisor — Shared Playbook

Sport-agnostic evaluation instructions. Pair this file with a sport config under `sports/`.

## Inputs

1. Load the active sport config (Yahoo URLs, positions, Rotowire hub, focus, schedule notes).
2. Do not invent league availability — Yahoo pages for that league are ground truth.

## Steps each run

1. **Roster** — Fetch the Yahoo team URL. Extract starters, bench, IR (or sport equivalent), injury/status flags, bye weeks if applicable, projected points, and ownership/start rates when shown.
2. **Free agents** — Fetch Yahoo free agents by each position in the config. Do not rely on the default first page alone; use position filters / sort by projection or ownership so stronger available players are visible.
3. **Context check** — After building the Yahoo shortlist (full roster + top FA targets under consideration — not the full FA pool):
   1. Write `players.json` with fields: `week`, and per player `name`, `position`, `nfl_team`, `opponent`, `role` (`roster` | `fa_target`). Form stats: `season_ppg` and `last3_ppg` from Yahoo **fantasy** points per game (not yards); optional `games_in_last3` (default 3). Easiest: set top-level `team_id` (e.g. `4`) and per player `yahoo_player_id` (the id in Yahoo player links, `https://sports.yahoo.com/nfl/players/{id}/` → `{id}`) and leave PPG out — the script backfills both from Yahoo Fantasy's own league stat views (season and **last 4 weeks**, already in league scoring). Agent-supplied PPG always wins over backfill. Season-only is enough for `season_underperform`; recent form is needed for `cold_last_3`. Players with no games (e.g. on IR all year) get `data_gaps: stats`. Optional but recommended: `kickoff_iso`, `venue_team` (home team for weather).
   2. Run: `python scripts/context_check.py --players players.json --out context_report.md` (optional `--json-out context_report.json`). Install deps from `scripts/requirements.txt` if needed.
   3. Read the report. Apply **suggested haircuts only as discounts** when reconciling projections:
      `adjusted = yahoo_proj × (1 − suggested_haircut_pct/100)`.
   4. Do not invent tags or haircuts beyond the report. Note any `data_gaps` in Sources.
   5. **Prerequisite:** this step needs a repo checkout and Python. If either is missing, **skip the script**, note the gap in Sources, and **do not invent haircuts**.
4. **Rotowire** — Fetch the sport’s Rotowire hub. Open current-period public articles for waiver wire, injuries/news, and rankings (or the sport’s equivalent). Skip paywalled pages and note that you skipped them.
5. **Reconcile** — Cross-check roster and top FA targets against Rotowire **and** context-check adjusted projections. Prefer Yahoo for who is actually available and owned; use Rotowire for injury/news narrative and ranking disagreement; use context-check tags to discount projection trust (never boost). Yahoo remains ground truth for availability; context check does not change ownership.
6. **Recommend** — In priority order:
   - **Must-do** adds/drops (only players confirmed available on Yahoo): who to claim, who to cut, rough claim priority
   - **IR / roster management**
   - **Optional** start/sit (or stream) notes when Yahoo and Rotowire clearly agree (after haircuts)
7. **Cite** — Briefly note when a pick is driven by Rotowire news vs Yahoo ownership/projection vs context-check haircuts. List `data_gaps` when present.
8. **Honesty** — If nothing is worth doing, say so. No fake urgency.
9. **Checklist** — End with a short execute-on-Yahoo checklist the manager can finish in under a minute.

## Haircut application rules

- Haircuts **only discount** projections; never boost.
- Stack tags from the context-check report; the script already applies form combo cap **25%** and overall cap **40%**.
- Locked tag values (also in sport config): `first_game_back` −20%, `season_underperform` −15%, `cold_last_3` −10%, `weather_pass_game` −10%, `weather_kick` −15%.
- If the script did not run, leave Yahoo/Rotowire projections unadjusted for form/weather and say so.

## Report format

```markdown
# Fantasy Advisor — {sport} — {date}

## Summary
One or two sentences.

## Must-do moves
- Priority 1: Add X / Drop Y — why (Yahoo + Rotowire + context-check if used)
- …

## IR / roster
- …

## Optional notes
- Start/sit or stream only if clearly warranted

## Sources checked
- Yahoo team / FA pages
- Context check report (or skipped: no checkout/Python) — note data_gaps
- Rotowire articles used (titles + URLs); paywalls skipped

## Execute on Yahoo
1. …
```

## Out of scope

- Executing adds/drops on Yahoo
- Trade negotiation messages to other managers
- Using paywalled Rotowire content
- Assuming private-league data without public page confirmation
- Inventing context-check haircuts without running the script
