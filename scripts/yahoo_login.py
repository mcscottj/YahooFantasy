#!/usr/bin/env python3
"""One-time Yahoo sign-in: saves a refresh token so scripts can read private leagues.

Run it yourself in a terminal (it asks for your app's client secret and
opens Yahoo in your browser; your Yahoo password never touches this script):

    cd scripts && python3 yahoo_login.py

Writes <repo>/.yahoo_oauth.json (gitignored, mode 600), then lists your teams.
"""

from __future__ import annotations

import argparse
import getpass
import sys
import webbrowser
from pathlib import Path

from context_check.yahoo_api import (
    DEFAULT_CREDENTIALS_PATH,
    OOB,
    Credentials,
    YahooApi,
    build_auth_url,
    exchange_code,
    list_my_teams,
    load_credentials,
    make_pkce_pair,
    parse_code,
    save_credentials,
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--credentials", type=Path, default=DEFAULT_CREDENTIALS_PATH)
    ap.add_argument(
        "--redirect-uri",
        default=None,
        help="Must match the app's Redirect URI on developer.yahoo.com; default 'oob'.",
    )
    ap.add_argument("--no-browser", action="store_true", help="Print the URL instead of opening it.")
    ap.add_argument(
        "--reset",
        action="store_true",
        help="Ignore saved credentials and ask for a (new) app's Client ID and Secret.",
    )
    args = ap.parse_args(argv)

    try:
        if args.reset:
            raise RuntimeError("reset requested")
        creds = load_credentials(args.credentials)
        print(f"Using saved app credentials from {args.credentials} (pass --reset for a new app).")
    except RuntimeError:
        print("Enter your Yahoo app credentials (developer.yahoo.com → My Apps).")
        client_id = input("Client ID (Consumer Key): ").strip()
        client_secret = getpass.getpass("Client Secret (Consumer Secret, hidden): ").strip()
        creds = Credentials(client_id=client_id, client_secret=client_secret)
    if args.redirect_uri:
        creds.redirect_uri = args.redirect_uri
    creds.redirect_uri = creds.redirect_uri or OOB

    verifier, challenge = make_pkce_pair()
    url = build_auth_url(creds, code_challenge=challenge)
    print("\n1. Sign in to Yahoo and click Agree:\n   " + url)
    if not args.no_browser:
        webbrowser.open(url)
    if creds.redirect_uri == OOB:
        prompt = "2. Paste the code Yahoo shows you: "
    else:
        prompt = "2. Paste the full URL your browser was sent to (it may show an error page; that's fine): "
    code = parse_code(input(prompt))

    exchange_code(creds, code, code_verifier=verifier)
    save_credentials(creds, args.credentials)
    print(f"\nSaved refresh token to {args.credentials}")

    teams = list_my_teams(YahooApi(creds))
    print("\nYour Yahoo fantasy teams:")
    for t in teams:
        print(f"  {t.game_code:<4} {t.season}  league {t.league_id:<8} team {t.team_id:<3} {t.team_name}  {t.url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
