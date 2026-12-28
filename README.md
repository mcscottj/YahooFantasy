# Yahoo Fantasy Advisor

Config-driven fantasy advisor for Yahoo Fantasy Sports. A Cursor Automation reads your public Yahoo team and free-agent pages, cross-checks [Rotowire](https://www.rotowire.com/), runs an optional **context check** (season form, first-game-back, weather haircuts), and recommends waiver / IR / lineup moves. Results show up as a Cursor agent-run notification; you can also run the automation manually anytime.

## Layout

```text
playbook.md                 # Shared evaluation + report format (all sports)
sports/
  nfl.md                    # NFL league URLs, positions, Rotowire, context-check thresholds
  nba.md                    # NBA (H2H points, private league via Yahoo API)
scripts/
  context_check.py          # CLI: players.json → context_report.md (NFL)
  nba_context_check.py      # CLI: NBA games-left / back-to-backs / haircuts
  yahoo_login.py            # one-time Yahoo OAuth sign-in (private leagues)
  yahoo_teams.py            # list your Yahoo teams via the API
  context_check/            # stats, injury, weather, scoring modules
  requirements.txt          # httpx, beautifulsoup4
  fixtures/                 # sample players.json + HTML/JSON fixtures
.cursor/automations/        # Automation prompt draft (NFL)
```

## NFL (current)

| | |
|--|--|
| Team | Scotty 2 Hotty |
| League / team | `55119` / `4` |
| Team page | https://football.fantasysports.yahoo.com/f1/55119/4 |
| Free agents | https://football.fantasysports.yahoo.com/f1/55119/players |
| Rotowire | https://www.rotowire.com/football/ |
| Schedule | Tuesdays and Thursdays 9:00 AM ET (Cursor Automation) |

## NBA (setup in progress)

| | |
|--|--|
| Scoring | Head-to-head points |
| League / team | `TODO` (fill from `python3 scripts/yahoo_teams.py nba`) |
| Data | Private league: Yahoo Fantasy API, **pending Yahoo approval** |
| Context check | `scripts/nba_context_check.py`: games left this week (ESPN schedule), back-to-backs, weekly projection |
| Schedule | Mon / Wed / Fri 9:00 AM ET (draft: `.cursor/automations/fantasy-advisor-nba.json`) |

```bash
cd scripts
python3 nba_context_check.py --players fixtures/nba/players.json --out /tmp/nba_report.md --offline
```

## How to run (automation)

1. Open **Cursor → Automations**.
2. Open **Weekly Fantasy Advisor (NFL)** (or create it from the draft if you have not saved it yet).
3. Confirm Cloud Agents are enabled: https://cursor.com/dashboard?tab=cloud-agents
4. Point the automation’s **git checkout** at this repo (and a branch with `scripts/`). The context-check step needs checkout + Python; without them the playbook says to skip the script and **not** invent haircuts.
5. Use **Test** for a manual check, or wait for the Tuesday / Thursday morning schedule.
6. When the run finishes, open the Cursor notification / run to read the report.

The automation should follow `playbook.md` using `sports/nfl.md`.

## Context check (local)

```bash
cd scripts
python3 -m pip install -r requirements.txt
# Offline dry-run (no network; uses fixtures):
python3 context_check.py \
  --players fixtures/players.json \
  --out /tmp/context_report.md \
  --json-out /tmp/context_report.json \
  --offline
# Live (weather needs network + kickoff_iso / venue_team; form needs season_ppg / last3_ppg):
python3 context_check.py --players players.json --out context_report.md
```

`players.json` carries Yahoo **fantasy** PPG per player: `season_ppg`, `last3_ppg`, and optional `games_in_last3` (default 3). Missing PPG is backfilled from Yahoo Fantasy league stat views (season `S_S_{season}` and last-4-weeks `S_L4W`, scored by the league itself); add top-level `team_id` and per-player `yahoo_player_id` for exact matches (otherwise players are matched by name). ESPN is not used for form. The offline example (`fixtures/players.json`) includes sample PPG fields.

Unit tests:

```bash
cd scripts
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

## Private leagues (Yahoo API)

Private leagues can't be scraped anonymously; `scripts/context_check/yahoo_api.py` reads them through the official Yahoo Fantasy API with OAuth 2.0.

1. Create an app at https://developer.yahoo.com/apps/ with **Fantasy Sports → Read** permission.
2. Run the one-time sign-in yourself (prompts for the client secret, opens Yahoo, saves a refresh token to the gitignored `.yahoo_oauth.json`, then lists your teams):
   ```bash
   cd scripts && python3 yahoo_login.py
   ```
   If your app's Redirect URI isn't `oob`, pass it with `--redirect-uri` and paste the URL the browser lands on.
3. Later: `python3 yahoo_teams.py nba` lists league / team ids.
4. Cloud runs (Cursor Automation): set secrets `YAHOO_CLIENT_ID`, `YAHOO_CLIENT_SECRET`, `YAHOO_REFRESH_TOKEN` (env vars override the file).

## Adding another sport

1. Copy `sports/nfl.md` → `sports/<sport>.md` and fill Yahoo + Rotowire URLs, positions, and waiver cadence.
2. Create a new Cursor Automation with that sport’s cron and a prompt that uses `playbook.md` + the new config.
3. Leave the shared playbook unchanged unless the evaluation rules themselves need to change.

## Git

Work on feature branches. Merge to `main` only when explicitly requested.
