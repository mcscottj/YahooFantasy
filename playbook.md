# Yahoo Fantasy Advisor — Shared Playbook

Sport-agnostic evaluation instructions. Pair this file with a sport config under `sports/`.

## Inputs

1. Load the active sport config (Yahoo URLs, positions, Rotowire hub, focus, schedule notes).
2. Do not invent league availability — Yahoo pages for that league are ground truth.

## Steps each run

1. **Roster** — Fetch the Yahoo team URL. Extract starters, bench, IR (or sport equivalent), injury/status flags, bye weeks if applicable, projected points, and ownership/start rates when shown.
2. **Free agents** — Fetch Yahoo free agents by each position in the config. Do not rely on the default first page alone; use position filters / sort by projection or ownership so stronger available players are visible.
3. **Rotowire** — Fetch the sport’s Rotowire hub. Open current-period public articles for waiver wire, injuries/news, and rankings (or the sport’s equivalent). Skip paywalled pages and note that you skipped them.
4. **Reconcile** — Cross-check roster and top FA targets against Rotowire. Prefer Yahoo for who is actually available and owned; use Rotowire for injury/news narrative and ranking disagreement.
5. **Recommend** — In priority order:
   - **Must-do** adds/drops (only players confirmed available on Yahoo): who to claim, who to cut, rough claim priority
   - **IR / roster management**
   - **Optional** start/sit (or stream) notes when Yahoo and Rotowire clearly agree
6. **Cite** — Briefly note when a pick is driven by Rotowire news vs Yahoo ownership/projection alone.
7. **Honesty** — If nothing is worth doing, say so. No fake urgency.
8. **Checklist** — End with a short execute-on-Yahoo checklist the manager can finish in under a minute.

## Report format

```markdown
# Fantasy Advisor — {sport} — {date}

## Summary
One or two sentences.

## Must-do moves
- Priority 1: Add X / Drop Y — why (Yahoo + Rotowire)
- …

## IR / roster
- …

## Optional notes
- Start/sit or stream only if clearly warranted

## Sources checked
- Yahoo team / FA pages
- Rotowire articles used (titles + URLs); paywalls skipped

## Execute on Yahoo
1. …
```

## Out of scope

- Executing adds/drops on Yahoo
- Trade negotiation messages to other managers
- Using paywalled Rotowire content
- Assuming private-league data without public page confirmation
