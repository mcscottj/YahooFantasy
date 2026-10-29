#!/usr/bin/env python3
"""CLI entrypoint for context-check haircuts.

Usage (after modules are wired):
  python scripts/context_check.py --players players.json --out context_report.md
"""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Context check for fantasy projection haircuts")
    parser.add_argument("--players", required=True, help="Path to players.json shortlist")
    parser.add_argument("--out", required=True, help="Output markdown report path")
    parser.add_argument("--json-out", default=None, help="Optional JSON report path")
    args = parser.parse_args(argv)

    # Full wiring lands in the cli-report task.
    print(
        f"context_check scaffold: players={args.players} out={args.out} "
        f"json_out={args.json_out}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
