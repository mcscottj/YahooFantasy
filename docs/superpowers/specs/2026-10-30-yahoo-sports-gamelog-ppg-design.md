# Yahoo Sports Game-Log PPG Backfill — Design

**Date:** 2026-10-30  
**Status:** Approved (locked for implementation)  
**Parent:** Yahoo PPG Form Stats (`2026-10-29-yahoo-ppg-form-stats-design.md`)

## Goal

When the agent cannot supply both Yahoo fantasy `season_ppg` and `last3_ppg` (midseason adds, FA targets without full team week logs), backfill missing PPG from public Yahoo Sports player game logs, scoring each game with **hardcoded league 55119** settings. Allow **season-only** form tagging when season PPG is known but last-3 is not.

## Problem

Live runs report `data_gaps: stats` for many players: season totals may be visible on fantasy pages, but a full game log (for last-3) is often missing. ESPN is not used for form. Sports pages like `https://sports.yahoo.com/nfl/players/40121/` expose weekly box-score lines (yards, receptions, TDs) that can be converted to fantasy points.

## Locked decisions

- Prefer agent-supplied `season_ppg` / `last3_ppg` when present
- Season-only path: if `season_ppg` present and `last3_ppg` missing → evaluate `season_underperform` only; do **not** invent `cold_last_3`
- Backfill: if `yahoo_player_id` present and PPG incomplete → fetch Sports game log, score with 55119 rules, fill missing season and/or last-3
- Scoring rules: **hardcoded** from `https://football.fantasysports.yahoo.com/f1/55119/settings` (option C); document settings URL for a future refresh — do **not** scrape settings every run
- No ESPN form path; no inventing tags without numbers
- Haircut table/caps, injury, weather unchanged

## Architecture

```text
players.json
  season_ppg / last3_ppg (optional)
  yahoo_player_id (optional)
        │
        ▼
context_check pipeline
  1. Use provided PPG where present
  2. If incomplete + yahoo_player_id → Sports game log → 55119 scorer → fill gaps
  3. Form:
       - both PPG → season_underperform + cold_last_3 as today
       - season only → season_underperform only
       - neither usable → data_gaps: stats; no form tags
```

## `players.json` additions

| Field | Type | Notes |
|-------|------|--------|
| `yahoo_player_id` | string | From Sports URL `…/nfl/players/{id}/` (e.g. `40121`) |

Existing: `season_ppg`, `last3_ppg`, optional `games_in_last3` (default 3 when last-3 is set).

## League 55119 scoring (hardcoded)

Source: fantasy settings page (refresh manually if commissioner changes rules).

**Offense**

| Stat | League value |
|------|----------------|
| Passing yards | 25 yards per point |
| Passing TD | 4 |
| Interceptions | −1 |
| Rushing yards | 10 yards per point |
| Rushing TD | 6 |
| Receptions | 0.5 |
| Receiving yards | 10 yards per point |
| Receiving TD | 6 |
| Return TD | 6 |
| 2-point conversions | 2 |
| Fumbles lost | −2 |
| Offensive fumble return TD | 6 |

**Kickers / DST** — document full bands in `sports/nfl.md`; implement when Sports log columns are available; otherwise leave PPG gap for that player.

Fractional points and negative points are enabled in the league.

## Module layout

| Path | Role |
|------|------|
| `scripts/context_check/scoring_rules.py` | Hardcoded 55119 rules; `points_for_game(stat_line) → float` |
| `scripts/context_check/yahoo_sports.py` | Fetch/parse Sports game-log HTML; weekly FPTS; season/last-3 PPG |
| `scripts/context_check/pipeline.py` | Resolution order; season-only form; wire `yahoo_player_id` |
| `scripts/fixtures/html/` | Sports-style game-log HTML fixture(s) |
| Docs / automation | Agent fills PPG when known; else `yahoo_player_id`; note approximation |

## Form / data_gap rules

- Both PPG available (agent and/or backfill) → full form tags via existing `suggest_tags`
- Only `season_ppg` → `FormInputs` with `games_in_last3=0` or equivalent so `cold_last_3` cannot fire; still run `season_underperform`
- No usable season PPG after backfill attempt → `data_gaps: ["stats"]`; no form tags
- Fetch failure with incomplete agent PPG → `data_gaps: ["stats"]` (do not invent last-3)

## Docs / automation

- Playbook + nfl.md + README + automation prompt: add `yahoo_player_id`; describe season-only and Sports backfill
- Note computed FPTS may diverge slightly from Yahoo’s official fantasy log when the Sports log omits rare plays (fum/2PC/etc.)
- After ship: re-paste live Automation prompt

## Testing

- Unit: hand-calculated WR/QB lines vs 55119 `points_for_game`
- Fixture HTML parse → season/last-3 PPG
- Pipeline: season-only → underperform, no cold; id backfill fills last3; both missing + no id → stats gap

## Out of scope

- Scraping settings every run
- Perfect parity with Yahoo private fantasy game logs
- Restoring ESPN form scraping

## Risks

- Sports HTML layout changes → isolate parser + fixture tests
- Incomplete stat columns → understated FPTS; document approximation
- Agent must supply `yahoo_player_id` when fantasy pages lack last-3
