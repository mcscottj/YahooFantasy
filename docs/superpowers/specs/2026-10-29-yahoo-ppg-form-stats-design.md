# Yahoo PPG Form Stats — Design

**Date:** 2026-10-29  
**Status:** Approved (locked for implementation)  
**Parent:** Context Check Source (`2026-10-29-context-check-source-design.md`)

## Goal

Stop relying on ESPN gamelog HTML for `season_underperform` / `cold_last_3`. The agent supplies Yahoo **fantasy** PPG on each player in `players.json`; the context-check script uses those values for form tags only.

## Problem

Live runs report `data_gaps: stats` for every player: ESPN gamelog pages have no parseable `FPTS` table, so form haircuts never apply. Injury and weather paths are unaffected.

## Locked decisions

- Source: **agent-supplied** from Yahoo pages (not ESPN, not a third-party API)
- Fields: `season_ppg` + `last3_ppg` (Yahoo fantasy points per game)
- Optional: `games_in_last3` (default **3** when `last3_ppg` is present)
- Missing either required PPG → `data_gaps: ["stats"]`; do not invent form tags
- No ESPN fallback for form
- Haircut table, caps, injury, and weather unchanged

## Architecture

```text
Yahoo roster/FA pages
  → agent writes players.json (incl. season_ppg, last3_ppg)
  → context_check.py
       form ← provided PPG
       injury / weather ← existing fetchers
  → tags + suggested_haircut_pct
  → playbook applies discounts
```

## `players.json` schema (form-related)

Existing fields unchanged (`week`, `name`, `position`, `nfl_team`, `opponent`, `role`, optional `kickoff_iso`, `venue_team`).

Additions:

| Field | Type | Required for form | Notes |
|-------|------|-------------------|--------|
| `season_ppg` | number | yes | Yahoo fantasy PPG (season) |
| `last3_ppg` | number | yes | Yahoo fantasy PPG over recent games |
| `games_in_last3` | int | no | Default 3 if `last3_ppg` set; used by `cold_last_3` min-sample rule |

`espn_player_id` is no longer used by the live stats path.

## Script behavior

1. If `season_ppg` and `last3_ppg` are both present and numeric → build `FormInputs` and run existing `suggest_tags` form rules.
2. Otherwise → append `stats` to `data_gaps`; leave form tags off.
3. Do not call live ESPN `fetch_player_stats` in the pipeline.
4. `stats.py` HTML parsers may remain for offline/unit fixtures only (or tests that feed PPG directly); they are not required for live automation.

## Docs / automation

Update playbook, `sports/nfl.md`, README, and the NFL automation prompt so the agent:

- Copies Yahoo fantasy season PPG and recent/last-3 PPG into `players.json` when writing the shortlist
- Treats those values as **fantasy points**, not raw yards
- Notes that form stats come from Yahoo via the agent; ESPN is not used for form

## Testing

- Unit: provided PPG → expected form tags / haircuts
- Unit: missing PPG → `data_gaps` includes `stats`, no form tags
- Fixture `players.json` includes sample PPG; offline dry-run does not need `espn_player_id` for form
- Injury + weather tests unchanged

## Out of scope

- Repairing ESPN HTML scraping for live form
- Sleeper / other third-party stats APIs
- Inventing PPG when Yahoo does not show them
- Changing haircut percentages or caps

## Risks

- Yahoo UI may not always show a clean last-3 average; agent may need to average visible recent game fantasy points. Document that approximation in `sports/nfl.md`.
- Agent omission of PPG fields will silently skip form haircuts (by design via `data_gap`).
