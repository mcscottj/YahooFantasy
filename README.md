# Yahoo Fantasy Advisor

Config-driven fantasy advisor for Yahoo Fantasy Sports. A Cursor Automation reads your public Yahoo team and free-agent pages, cross-checks [Rotowire](https://www.rotowire.com/), and recommends waiver / IR / lineup moves. Results show up as a Cursor agent-run notification; you can also run the automation manually anytime.

## Layout

```text
playbook.md       # Shared evaluation + report format (all sports)
sports/
  nfl.md          # NFL league URLs, positions, Rotowire, schedule notes
  # add baseball.md, basketball.md, … later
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

## How to run

1. Open **Cursor → Automations**.
2. Open **Weekly Fantasy Advisor (NFL)** (or create it from the draft if you have not saved it yet).
3. Confirm Cloud Agents are enabled: https://cursor.com/dashboard?tab=cloud-agents
4. Use **Test** for a manual check, or wait for the Tuesday / Thursday morning schedule.
5. When the run finishes, open the Cursor notification / run to read the report.

The automation should follow `playbook.md` using `sports/nfl.md`. Point the automation’s git checkout at this repo and branch once a remote is available.

## Adding another sport

1. Copy `sports/nfl.md` → `sports/<sport>.md` and fill Yahoo + Rotowire URLs, positions, and waiver cadence.
2. Create a new Cursor Automation with that sport’s cron and a prompt that uses `playbook.md` + the new config.
3. Leave the shared playbook unchanged unless the evaluation rules themselves need to change.

## Git

Work on feature branches. Merge to `main` only when explicitly requested.
