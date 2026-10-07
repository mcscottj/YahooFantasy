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

## Sport-specific notes

- Account for bye weeks and IR slots (injured WRs on IR, etc.).
- Kickers and DST are streamable; only recommend a swap when the upgrade is clear.
- Tuesday runs: prioritize waiver claims over Sunday start/sit tinkering.
- Thursday runs: focus on mid-week free-agent / injury updates and anything still actionable before the weekend.
