#!/usr/bin/env python3
"""NBA (H2H points) context check: games left this week, back-to-backs, haircuts.

Usage:
  python scripts/nba_context_check.py --players players.json --out context_report.md
  python scripts/nba_context_check.py --players scripts/fixtures/nba/players.json \\
      --out /tmp/nba_report.md --offline
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from context_check.nba import format_json, format_markdown, run_nba_check
from context_check.nba_schedule import fetch_games, yahoo_week_bounds

FIXTURES = _SCRIPTS_DIR / "fixtures" / "nba"


def _fixture_day(root: Path):
    def fetch(day: date):
        path = root / f"scoreboard_{day.strftime('%Y%m%d')}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"events": []}

    return fetch


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="NBA H2H points context check")
    ap.add_argument("--players", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--as-of", default=None, help="YYYY-MM-DD; count games from this day (default: players.json as_of, else today)")
    ap.add_argument("--offline", action="store_true", help="Use scripts/fixtures/nba scoreboards (no network)")
    args = ap.parse_args(argv)

    try:
        payload = json.loads(Path(args.players).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"error: cannot read {args.players}: {exc}", file=sys.stderr)
        return 1

    as_of_text = args.as_of or (payload.get("as_of") if isinstance(payload, dict) else None)
    as_of = date.fromisoformat(as_of_text) if as_of_text else date.today()
    start, end = yahoo_week_bounds(as_of)

    try:
        games = fetch_games(start, end, _fixture_day(FIXTURES) if args.offline else None)
    except Exception as exc:  # schedule is optional: report it as a data gap
        print(f"warning: schedule unavailable ({exc}); games_left will be n/a", file=sys.stderr)
        games = None

    try:
        report = run_nba_check(payload, games, as_of)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    Path(args.out).write_text(format_markdown(report), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(format_json(report), encoding="utf-8")
    print(f"nba_context_check: wrote {args.out} ({len(report.players)} players)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
