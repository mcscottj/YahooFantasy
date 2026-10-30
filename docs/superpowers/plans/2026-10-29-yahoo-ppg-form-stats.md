# Yahoo PPG Form Stats Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Use agent-supplied Yahoo fantasy `season_ppg` / `last3_ppg` in `players.json` for form haircuts; remove live ESPN stats fetch from the context-check pipeline.

**Architecture:** Extend `PlayerInput` + `parse_players_payload` to read PPG fields; `evaluate_player` builds `FormInputs` from those values (default `games_in_last3=3`) or records `data_gaps: stats`. Injury/weather unchanged. Update fixtures, playbook, nfl.md, README, and automation prompt. Work on branch `feat/yahoo-ppg-form-stats` (do not delete after merge).

**Tech Stack:** Python 3, existing `unittest`, `scripts/context_check/` package.

**Spec:** `docs/superpowers/specs/2026-10-29-yahoo-ppg-form-stats-design.md`

## Global Constraints

- No API keys; no ESPN fallback for form
- PPG means Yahoo **fantasy** points per game
- Missing `season_ppg` or `last3_ppg` → `data_gaps` includes `stats`; do not invent form tags
- Optional `games_in_last3`; default **3** when `last3_ppg` present
- Haircut table/caps unchanged; injury + weather unchanged
- Feature branch; merge to `main` only on explicit request; **do not delete** the branch after merge
- Commit only when the user explicitly asks

---

## File map

| Path | Role |
|------|------|
| `scripts/context_check/pipeline.py` | Parse PPG fields; form from provided PPG; drop live ESPN stats call |
| `scripts/context_check.py` | Stop injecting `espn_player_id` for offline form (optional cleanup) |
| `scripts/context_check/fixtures_providers.py` | Offline form no longer needs stats HTML map for pipeline form (injury/weather only) |
| `scripts/fixtures/players.json` | Add sample `season_ppg` / `last3_ppg` |
| `scripts/tests/test_pipeline_report.py` | PPG present/missing tests; update offline expectations |
| `playbook.md` | Agent must write Yahoo fantasy PPG into `players.json` |
| `sports/nfl.md` | Form stats from Yahoo via agent; last-3 approximation note |
| `README.md` | Document PPG fields |
| `.cursor/automations/weekly-fantasy-advisor-nfl.json` | Inline same instruction |
| `docs/superpowers/specs/2026-10-29-yahoo-ppg-form-stats-design.md` | Already written; include in branch commit when user asks |

`scripts/context_check/stats.py` and `scripts/tests/test_stats.py` stay (fixture HTML parsers for unit tests); live pipeline must not call `fetch_player_stats`.

---

### Task 1: Pipeline reads Yahoo PPG for form tags

**Files:**

- Modify: `scripts/context_check/pipeline.py`
- Modify: `scripts/tests/test_pipeline_report.py`
- Modify: `scripts/fixtures/players.json`
- Modify: `scripts/context_check.py` (remove offline `espn_player_id` injection used only for form)
- Modify: `scripts/context_check/fixtures_providers.py` (optional: leave `fetch_stats` unused by pipeline)

**Interfaces:**

- Consumes: `FormInputs`, `suggest_tags`, `apply_haircuts` from `scoring.py`
- Produces: `PlayerInput.season_ppg: float | None`, `PlayerInput.last3_ppg: float | None`, `PlayerInput.games_in_last3: int | None`; form tags from provided PPG only

- [ ] **Step 1: Write failing tests** for provided vs missing PPG

Add to `scripts/tests/test_pipeline_report.py`:

```python
class ProvidedPpgFormTests(unittest.TestCase):
    def test_parses_ppg_fields(self) -> None:
        week, kickoff, players = parse_players_payload(
            {
                "week": 8,
                "players": [
                    {
                        "name": "A",
                        "position": "WR",
                        "nfl_team": "SEA",
                        "season_ppg": 8.0,
                        "last3_ppg": 4.0,
                        "games_in_last3": 3,
                    }
                ],
            }
        )
        self.assertEqual(players[0].season_ppg, 8.0)
        self.assertEqual(players[0].last3_ppg, 4.0)
        self.assertEqual(players[0].games_in_last3, 3)

    def test_form_tags_from_provided_ppg_no_stats_fetcher(self) -> None:
        # WR floor 9 → underperform; last3 4 <= 0.7*8 → cold
        payload = {
            "week": 8,
            "kickoff_iso": "2026-10-26T17:00",
            "players": [
                {
                    "name": "Cold Wr",
                    "position": "WR",
                    "nfl_team": "SEA",
                    "opponent": "ATL",
                    "role": "roster",
                    "venue_team": "ATL",  # dome → no weather tags
                    "season_ppg": 8.0,
                    "last3_ppg": 4.0,
                }
            ],
        }
        _, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_stats=None,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
        )
        p = report.players[0]
        self.assertIn("season_underperform", p.tags)
        self.assertIn("cold_last_3", p.tags)
        self.assertNotIn("stats", p.data_gaps)
        self.assertEqual(p.season_ppg, 8.0)
        self.assertEqual(p.last3_ppg, 4.0)

    def test_missing_ppg_is_stats_data_gap_no_form_tags(self) -> None:
        payload = {
            "week": 8,
            "kickoff_iso": "2026-10-26T17:00",
            "players": [
                {
                    "name": "No Ppg",
                    "position": "QB",
                    "nfl_team": "KC",
                    "opponent": "BUF",
                    "role": "roster",
                    "venue_team": "KC",
                }
            ],
        }
        _, fetch_injury, fetch_weather = make_fixture_providers(FIXTURES)
        report = run_context_check(
            payload,
            fetch_stats=None,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
        )
        p = report.players[0]
        self.assertIn("stats", p.data_gaps)
        self.assertNotIn("season_underperform", p.tags)
        self.assertNotIn("cold_last_3", p.tags)
        # weather may still apply for outdoor KC
        self.assertIsNone(p.season_ppg)
        self.assertIsNone(p.last3_ppg)
```

Update `OfflinePipelineTests` / fixture expectations: form comes from PPG on `players.json`, not `espn_player_id`. Update `test_cli_offline_writes_files` if it assumed ESPN form.

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
cd scripts && PYTHONPATH=. python3 -m unittest tests.test_pipeline_report.ProvidedPpgFormTests -v
```

Expected: FAIL (e.g. `PlayerInput` has no `season_ppg`, or form tags missing).

- [ ] **Step 3: Implement pipeline PPG path**

In `PlayerInput`, add:

```python
season_ppg: float | None = None
last3_ppg: float | None = None
games_in_last3: int | None = None
```

In `parse_players_payload`, parse optional numbers:

```python
def _optional_float(row: dict, key: str) -> float | None:
    if key not in row or row[key] is None:
        return None
    return float(row[key])

def _optional_int(row: dict, key: str) -> int | None:
    if key not in row or row[key] is None:
        return None
    return int(row[key])
```

Set on `PlayerInput`:

- `season_ppg=_optional_float(row, "season_ppg")`
- `last3_ppg=_optional_float(row, "last3_ppg")`
- `games_in_last3=_optional_int(row, "games_in_last3")`

In `evaluate_player`, **replace** the ESPN `fetch_stats` / `espn_player_id` block with:

```python
stats_ok = player.season_ppg is not None and player.last3_ppg is not None
if not stats_ok:
    data_gaps.append("stats")
    form = None
else:
    games = player.games_in_last3 if player.games_in_last3 is not None else 3
    form = FormInputs(
        position=player.position,
        season_ppg=float(player.season_ppg),
        last3_ppg=float(player.last3_ppg),
        games_in_last3=games,
    )

# Report PPG from input (not from ESPN):
season_ppg = float(player.season_ppg) if player.season_ppg is not None else None
last3_ppg = float(player.last3_ppg) if player.last3_ppg is not None else None
```

Remove `fetch_stats` parameter usage for form (may leave the kwarg deprecated unused for API stability, or remove from `evaluate_player` / `run_context_check` and update call sites). Prefer **removing** `fetch_stats` from `evaluate_player` and `run_context_check` signatures and from CLI offline injection.

Remove from `scripts/context_check.py` the offline loop that sets `espn_player_id`.

Update `scripts/fixtures/players.json` with realistic sample PPG, e.g.:

```json
{
  "week": 8,
  "kickoff_iso": "2026-10-26T17:00",
  "players": [
    {
      "name": "Patrick Mahomes",
      "position": "QB",
      "nfl_team": "KC",
      "opponent": "BUF",
      "role": "roster",
      "venue_team": "KC",
      "season_ppg": 18.5,
      "last3_ppg": 12.0
    },
    {
      "name": "Justin Tucker",
      "position": "K",
      "nfl_team": "BAL",
      "opponent": "CLE",
      "role": "fa_target",
      "venue_team": "BAL",
      "season_ppg": 8.0,
      "last3_ppg": 9.0
    },
    {
      "name": "Tyler Lockett",
      "position": "WR",
      "nfl_team": "SEA",
      "opponent": "ATL",
      "role": "roster",
      "venue_team": "ATL",
      "season_ppg": 8.0,
      "last3_ppg": 4.0
    }
  ]
}
```

Adjust `OfflinePipelineTests` to assert Lockett form tags from PPG (`season_underperform`, `cold_last_3`) plus `first_game_back` from injury fixture; Mahomes may get `cold_last_3` if 12 ≤ 0.7×18.5; no `stats` in `data_gaps` when PPG present.

- [ ] **Step 4: Run full unit suite**

```bash
cd scripts && PYTHONPATH=. python3 -m unittest discover -s tests -v
```

Expected: all tests PASS.

- [ ] **Step 5: Commit only if user asked**

```bash
git add scripts/context_check/pipeline.py scripts/context_check.py scripts/fixtures/players.json scripts/tests/test_pipeline_report.py scripts/context_check/fixtures_providers.py
git commit -m "$(cat <<'EOF'
Use Yahoo fantasy PPG from players.json for form haircuts.

Stop calling ESPN for season/last-3 form tags; missing PPG becomes a stats data_gap.
EOF
)"
```

---

### Task 2: Docs and automation prompt

**Files:**

- Modify: `playbook.md`
- Modify: `sports/nfl.md`
- Modify: `README.md`
- Modify: `.cursor/automations/weekly-fantasy-advisor-nfl.json`
- Include: `docs/superpowers/specs/2026-10-29-yahoo-ppg-form-stats-design.md` (already on branch as untracked)

**Interfaces:**

- Consumes: Task 1 schema (`season_ppg`, `last3_ppg`, optional `games_in_last3`)
- Produces: agent instructions that fill those fields from Yahoo fantasy PPG

- [ ] **Step 1: Update playbook context-check step**

In the `players.json` bullet, require:

- `season_ppg` and `last3_ppg` from Yahoo **fantasy** points (not yards)
- optional `games_in_last3` (default 3)
- If Yahoo does not show a last-3 average, average the last 2–3 visible weekly fantasy point totals; if still unknown, omit fields and accept `data_gap: stats`

Remove any implication that `espn_player_id` is needed for form.

- [ ] **Step 2: Update** `sports/nfl.md` **Context check section**

Replace ESPN form-stats notes with:

- Form PPG is agent-supplied Yahoo fantasy PPG
- ESPN is not used for form
- Last-3 may be approximated from recent weekly fantasy points when Yahoo has no explicit last-3 average

- [ ] **Step 3: Update README context-check section**

Document `season_ppg` / `last3_ppg` on `players.json`; offline example still uses fixtures with those fields.

- [ ] **Step 4: Update automation JSON prompt**

In step 3 (Context check), change the `players.json` field list to include `season_ppg`, `last3_ppg`, optional `games_in_last3`, and drop `espn_player_id` for form. State values are Yahoo fantasy PPG.

After merge, user must **re-paste** the prompt into the live Cursor Automation (repo JSON does not auto-update the saved automation).

- [ ] **Step 5: Smoke dry-run**

```bash
cd scripts && python3 context_check.py \
  --players fixtures/players.json \
  --out /tmp/context_report.md \
  --json-out /tmp/context_report.json \
  --offline
```

Expected: stderr reports players with haircuts; markdown shows season/last3 PPG for fixture players; Lockett includes form tags; no universal `data_gaps: stats` when PPG present.

- [ ] **Step 6: Commit only if user asked**

```bash
git add playbook.md sports/nfl.md README.md .cursor/automations/weekly-fantasy-advisor-nfl.json docs/superpowers/specs/2026-10-29-yahoo-ppg-form-stats-design.md docs/superpowers/plans/2026-10-29-yahoo-ppg-form-stats.md
git commit -m "$(cat <<'EOF'
Document Yahoo fantasy PPG fields for context-check form tags.

EOF
)"
```

---

## Spec coverage checklist

| Spec requirement | Task |
|------------------|------|
| Agent-supplied `season_ppg` + `last3_ppg` | Task 1 |
| Optional `games_in_last3` default 3 | Task 1 |
| Missing PPG → `data_gaps: stats`, no form tags | Task 1 |
| No live ESPN form fetch | Task 1 |
| Docs + automation prompt | Task 2 |
| Fixture PPG + tests | Task 1–2 |
| Injury/weather unchanged | (no task; leave alone) |

## Placeholder scan

None intentional. Commit steps gated on explicit user request.
