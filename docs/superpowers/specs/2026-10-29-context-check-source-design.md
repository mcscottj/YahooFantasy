# Context Check Source — Design

**Date:** 2026-10-29  
**Status:** Approved (locked for implementation)

## Goal

Add a higher-priority context source (season form, first-game-back injury, weather) that discounts Yahoo/Rotowire projections via explicit haircuts for roster + top FA targets.

## Architecture

Two-phase agent flow:

1. Agent builds `players.json` from the Yahoo shortlist (roster + top FA targets).
2. Agent runs `scripts/context_check.py`.
3. Agent reads the compact report and applies suggested haircuts before trusting raw projections.

The script gathers **facts only** (tags + suggested haircut %). The playbook owns decision use. Yahoo remains ground truth for availability; context check overrides projection *trust*, not ownership.

```mermaid
flowchart LR
  Yahoo --> Shortlist
  Shortlist --> PlayersJson
  PlayersJson --> ContextCheck
  ContextCheck --> Report
  Report --> Reconcile
  Rotowire --> Reconcile
  Reconcile --> Advice
```

## Tech stack

- Python 3
- `httpx` + `beautifulsoup4` for public HTML
- Open-Meteo forecast API (no API key)
- Public ESPN (or equivalent) stats / injury pages
- Markdown playbook + automation prompt updates

## Global constraints

- No API keys
- Haircuts only discount (never boost)
- Scope: roster + top FA targets (not full FA pools)
- Stack haircuts; form tags cap 25% combined; overall cap 40%
- Per-player `data_gap` on fetch failure; do not invent tags
- Yahoo remains ground truth for availability

## Haircut table (locked)

| Tag | Haircut | Notes |
|-----|---------|--------|
| `first_game_back` | −20% | Returning from injury / absence |
| `season_underperform` | −15% | Season PPG below position floor |
| `cold_last_3` | −10% | Recent form cold vs season |
| `weather_pass_game` | −10% | QB/WR/TE/K; outdoor adverse weather |
| `weather_kick` | −15% | K only; wind ≥20 mph |

- Form combo (`season_underperform` + `cold_last_3`) capped at **25%** combined
- Overall stacked haircut capped at **40%**

## Thresholds (initial; also recorded in `sports/nfl.md`)

- Season floors (PPG): QB 15, RB 10, WR 9, TE 7, K 7, DEF 7
- `cold_last_3`: last-3 PPG ≤ 70% of season PPG (min 2 games in sample)
- Weather: dome → no weather tags; wind ≥15 mph and/or precip ≥50% → `weather_pass_game`; wind ≥20 → `weather_kick` for K

## Agent flow change

1. Yahoo roster + FAs (unchanged)
2. Write `players.json` with fields: `week`, `name`, `position`, `nfl_team`, `opponent`, `role`
3. `python scripts/context_check.py --players players.json --out context_report.md`
4. Rotowire (unchanged)
5. Reconcile using **adjusted** projections: `yahoo_proj × (1 − suggested_haircut_pct/100)` when tags present
6. Cite context-check in Sources; note any `data_gap`s

If the automation lacks repo checkout or Python, skip the script, note the gap, and **do not invent haircuts**.

## Module layout

| Path | Role |
|------|------|
| `scripts/context_check.py` | CLI entrypoint |
| `scripts/context_check/stats.py` | Season / recent PPG from public pages |
| `scripts/context_check/injury.py` | First-game-back signal |
| `scripts/context_check/weather.py` | Open-Meteo forecast at kickoff window |
| `scripts/context_check/scoring.py` | Tag rules + haircut stacking / caps |
| `scripts/context_check/stadiums.py` | NFL team → city / lat-lon / dome flag |
| `scripts/requirements.txt` | `httpx`, `beautifulsoup4` |
| `scripts/fixtures/` | Sample `players.json`, HTML fixtures, expected tags |

## Risks

- Public HTML scrapers will break; keep parsing isolated and fixture-tested
- Custom Yahoo scoring may diverge slightly from ESPN fantasy points — document approximation in `sports/nfl.md`
- Automation environment must include checkout + Python for the script to run
