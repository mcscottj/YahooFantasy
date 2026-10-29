#!/usr/bin/env python3
"""CLI entrypoint for context-check haircuts.

Usage:
  python scripts/context_check.py --players players.json --out context_report.md
  python scripts/context_check.py --players scripts/fixtures/players.json \\
      --out /tmp/context_report.md --json-out /tmp/context_report.json --offline
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow `python scripts/context_check.py` without installing the package.
_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from context_check.fixtures_providers import make_fixture_providers
from context_check.pipeline import run_context_check
from context_check.report import format_json, format_markdown


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Context check for fantasy projection haircuts"
    )
    parser.add_argument(
        "--players", required=True, help="Path to players.json shortlist"
    )
    parser.add_argument("--out", required=True, help="Output markdown report path")
    parser.add_argument(
        "--json-out", default=None, help="Optional JSON report path"
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use scripts/fixtures providers (no network) for dry-runs",
    )
    parser.add_argument(
        "--fixtures-root",
        default=None,
        help="Override fixtures directory when using --offline",
    )
    args = parser.parse_args(argv)

    players_path = Path(args.players)
    try:
        payload = json.loads(players_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"error: players file not found: {players_path}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON in {players_path}: {exc}", file=sys.stderr)
        return 1

    fetch_stats = fetch_injury = fetch_weather = None
    if args.offline:
        root = Path(args.fixtures_root) if args.fixtures_root else None
        fetch_stats, fetch_injury, fetch_weather = make_fixture_providers(root)
        # Map missing espn ids to fixture name keys so offline stats resolve.
        for row in payload.get("players") or []:
            if isinstance(row, dict) and not row.get("espn_player_id"):
                name = str(row.get("name") or "").strip().lower()
                if name:
                    row["espn_player_id"] = f"fixture:{name}"

    try:
        report = run_context_check(
            payload,
            fetch_stats=fetch_stats,
            fetch_injury=fetch_injury,
            fetch_weather=fetch_weather,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(format_markdown(report), encoding="utf-8")

    if args.json_out:
        json_path = Path(args.json_out)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(format_json(report), encoding="utf-8")

    n = len(report.players)
    tagged = sum(1 for p in report.players if p.suggested_haircut_pct > 0)
    gaps = sum(1 for p in report.players if p.data_gaps)
    print(
        f"context_check: wrote {out_path} ({n} players, "
        f"{tagged} with haircuts, {gaps} with data_gaps)",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
