"""Tests for the Yahoo Fantasy API OAuth client (no network)."""

from __future__ import annotations

import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from context_check.yahoo_api import (
    TOKEN_URL,
    Credentials,
    YahooApi,
    build_auth_url,
    exchange_code,
    list_my_teams,
    load_credentials,
    make_pkce_pair,
    parse_code,
    parse_user_teams,
    save_credentials,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "yahoo_api_user_teams.json"


class CredentialsTests(unittest.TestCase):
    def test_env_overrides_file(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "oauth.json"
            save_credentials(Credentials("file-id", "file-secret", "file-rt"), path)
            creds = load_credentials(path, env={"YAHOO_REFRESH_TOKEN": "env-rt"})
            self.assertEqual(creds.client_id, "file-id")
            self.assertEqual(creds.refresh_token, "env-rt")
            self.assertEqual(creds.redirect_uri, "oob")

    def test_missing_credentials_raises(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):
                load_credentials(Path(d) / "none.json", env={})


class AuthFlowTests(unittest.TestCase):
    def test_auth_url_has_client_and_oob(self) -> None:
        url = build_auth_url(Credentials("abc", "s"))
        self.assertIn("client_id=abc", url)
        self.assertIn("redirect_uri=oob", url)
        self.assertIn("response_type=code", url)

    def test_parse_code_accepts_bare_code_or_url(self) -> None:
        self.assertEqual(parse_code("  xyz123 \n"), "xyz123")
        self.assertEqual(parse_code("https://localhost:8000/cb?code=abc&state=1"), "abc")

    def test_exchange_code_stores_refresh_token(self) -> None:
        calls = []

        def post(url, data, auth):
            calls.append((url, data, auth))
            return {"access_token": "at", "refresh_token": "rt", "expires_in": 3600}

        creds = Credentials("id", "secret")
        exchange_code(creds, "code1", code_verifier="ver", post=post)
        self.assertEqual(creds.refresh_token, "rt")
        url, data, auth = calls[0]
        self.assertEqual(url, TOKEN_URL)
        self.assertEqual(data["grant_type"], "authorization_code")
        self.assertEqual(data["code"], "code1")
        self.assertEqual(data["code_verifier"], "ver")
        self.assertEqual(auth, ("id", "secret"))

    def test_pkce_pair_matches_rfc7636_s256(self) -> None:
        verifier, challenge = make_pkce_pair()
        self.assertTrue(43 <= len(verifier) <= 128)
        expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        self.assertEqual(challenge, expected)
        self.assertNotEqual(make_pkce_pair()[0], verifier)

    def test_auth_url_carries_pkce_challenge(self) -> None:
        url = build_auth_url(Credentials("abc", "s"), code_challenge="chal")
        self.assertIn("code_challenge=chal", url)
        self.assertIn("code_challenge_method=S256", url)


class YahooApiTests(unittest.TestCase):
    def test_refreshes_once_then_reuses_token_until_expiry(self) -> None:
        now = [1000.0]
        posts, gets = [], []

        def post(url, data, auth):
            posts.append(data)
            return {"access_token": f"at{len(posts)}", "expires_in": 3600}

        def get(url, token):
            gets.append((url, token))
            return {}

        api = YahooApi(Credentials("id", "s", "rt"), post=post, get=get, clock=lambda: now[0])
        api.get("users;use_login=1/games")
        api.get("league/x")
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]["grant_type"], "refresh_token")
        self.assertTrue(gets[0][0].endswith("/users;use_login=1/games?format=json"))
        now[0] += 3600
        api.get("league/x")
        self.assertEqual(len(posts), 2)
        self.assertEqual(gets[-1][1], "at2")

    def test_list_my_teams_requests_game_filter(self) -> None:
        urls = []
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))

        def get(url, token):
            urls.append(url)
            return data

        api = YahooApi(
            Credentials("id", "s", "rt"),
            post=lambda *_: {"access_token": "at", "expires_in": 3600},
            get=get,
        )
        list_my_teams(api, ["nba"])
        self.assertIn("/users;use_login=1/games;game_keys=nba/teams?format=json", urls[0])


class ParseUserTeamsTests(unittest.TestCase):
    def test_parses_nested_yahoo_json(self) -> None:
        teams = parse_user_teams(json.loads(FIXTURE.read_text(encoding="utf-8")))
        self.assertEqual(len(teams), 2)
        nba, nfl = teams
        self.assertEqual(nba.game_code, "nba")
        self.assertEqual(nba.season, "2026")
        self.assertEqual(nba.league_id, "98765")
        self.assertEqual(nba.team_id, "3")
        self.assertEqual(nba.team_name, "Hoop Dreams")
        self.assertEqual(nfl.league_id, "55119")
        self.assertEqual(nfl.team_name, "Scotty 2 Hotty")


if __name__ == "__main__":
    unittest.main()
