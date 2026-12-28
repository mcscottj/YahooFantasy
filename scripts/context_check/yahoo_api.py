"""Yahoo Fantasy Sports API client (OAuth 2.0) for private leagues.

Public league pages can be scraped anonymously; private leagues cannot. The
official API reads any league the signed-in user belongs to.

Credentials come from environment variables first (for Cursor cloud runs):
    YAHOO_CLIENT_ID, YAHOO_CLIENT_SECRET, YAHOO_REFRESH_TOKEN
and otherwise from a gitignored JSON file (default: <repo>/.yahoo_oauth.json),
written once by `scripts/yahoo_login.py`.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import parse_qs, urlencode, urlparse

AUTH_URL = "https://api.login.yahoo.com/oauth2/request_auth"
TOKEN_URL = "https://api.login.yahoo.com/oauth2/get_token"
API_BASE = "https://fantasysports.yahooapis.com/fantasy/v2"
OOB = "oob"

DEFAULT_CREDENTIALS_PATH = Path(__file__).resolve().parents[2] / ".yahoo_oauth.json"

# (url, form data, basic-auth tuple) -> parsed JSON
PostFn = Callable[[str, Dict[str, str], tuple], Dict[str, Any]]
# (url, bearer token) -> parsed JSON
GetFn = Callable[[str, str], Dict[str, Any]]


@dataclass
class Credentials:
    client_id: str
    client_secret: str
    refresh_token: Optional[str] = None
    redirect_uri: str = OOB


def load_credentials(
    path: Path = DEFAULT_CREDENTIALS_PATH, env: Optional[Dict[str, str]] = None
) -> Credentials:
    env = os.environ if env is None else env
    data: Dict[str, Any] = {}
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
    client_id = env.get("YAHOO_CLIENT_ID") or data.get("client_id")
    # Public (PKCE) apps have no secret, so an empty one is allowed.
    client_secret = env.get("YAHOO_CLIENT_SECRET") or data.get("client_secret") or ""
    if not client_id:
        raise RuntimeError(
            "Yahoo credentials missing: set YAHOO_CLIENT_ID / YAHOO_CLIENT_SECRET "
            f"or run scripts/yahoo_login.py (writes {path})."
        )
    return Credentials(
        client_id=client_id,
        client_secret=client_secret,
        refresh_token=env.get("YAHOO_REFRESH_TOKEN") or data.get("refresh_token"),
        redirect_uri=env.get("YAHOO_REDIRECT_URI") or data.get("redirect_uri") or OOB,
    )


def save_credentials(creds: Credentials, path: Path = DEFAULT_CREDENTIALS_PATH) -> None:
    path.write_text(json.dumps(asdict(creds), indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def make_pkce_pair() -> tuple:
    """PKCE (RFC 7636): random verifier + its S256 challenge. Yahoo requires it."""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).rstrip(b"=").decode("ascii")
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def build_auth_url(creds: Credentials, code_challenge: Optional[str] = None) -> str:
    params = {
        "client_id": creds.client_id,
        "redirect_uri": creds.redirect_uri,
        "response_type": "code",
        "language": "en-us",
    }
    if code_challenge:
        params["code_challenge"] = code_challenge
        params["code_challenge_method"] = "S256"
    return f"{AUTH_URL}?{urlencode(params)}"


def parse_code(text: str) -> str:
    """Accept either the bare code Yahoo shows (oob) or the full redirected URL."""
    text = text.strip()
    if "code=" in text:
        codes = parse_qs(urlparse(text).query).get("code")
        if codes:
            return codes[0]
    return text


def _default_post(url: str, data: Dict[str, str], auth: tuple) -> Dict[str, Any]:
    import httpx

    resp = httpx.post(url, data=data, auth=auth, timeout=20.0)
    if resp.status_code >= 400:
        raise RuntimeError(f"Yahoo token request failed: HTTP {resp.status_code} {resp.text}")
    return resp.json()


def exchange_code(
    creds: Credentials,
    code: str,
    code_verifier: Optional[str] = None,
    post: Optional[PostFn] = None,
) -> Dict[str, Any]:
    """Trade a one-time authorization code for tokens; stores the refresh token on creds."""
    post = post or _default_post
    data = {"grant_type": "authorization_code", "redirect_uri": creds.redirect_uri, "code": code}
    if code_verifier:
        data["code_verifier"] = code_verifier
    tokens = post(TOKEN_URL, data, (creds.client_id, creds.client_secret))
    creds.refresh_token = tokens["refresh_token"]
    return tokens


def refresh_access_token(creds: Credentials, post: Optional[PostFn] = None) -> Dict[str, Any]:
    if not creds.refresh_token:
        raise RuntimeError("No Yahoo refresh token: run scripts/yahoo_login.py first.")
    post = post or _default_post
    tokens = post(
        TOKEN_URL,
        {
            "grant_type": "refresh_token",
            "redirect_uri": creds.redirect_uri,
            "refresh_token": creds.refresh_token,
        },
        (creds.client_id, creds.client_secret),
    )
    if tokens.get("refresh_token"):
        creds.refresh_token = tokens["refresh_token"]
    return tokens


def _default_get(url: str, token: str) -> Dict[str, Any]:
    import httpx

    last_exc: Optional[Exception] = None
    for attempt in range(3):
        if attempt:
            time.sleep(2 * attempt)
        try:
            resp = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=20.0)
            if resp.status_code in (429, 999) or resp.status_code >= 500:
                last_exc = RuntimeError(f"HTTP {resp.status_code}")
                continue
            if resp.status_code >= 400:
                raise RuntimeError(f"Yahoo API error: HTTP {resp.status_code} {resp.text[:300]}")
            return resp.json()
        except RuntimeError:
            raise
        except Exception as exc:  # network blip: retry
            last_exc = exc
    raise last_exc or RuntimeError("Yahoo API request failed")


class YahooApi:
    """Thin authenticated GET wrapper; refreshes the access token when it expires."""

    def __init__(
        self,
        creds: Credentials,
        post: Optional[PostFn] = None,
        get: Optional[GetFn] = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.creds = creds
        self._post = post
        self._get = get or _default_get
        self._clock = clock
        self._token: Optional[str] = None
        self._expires_at = 0.0

    def _access_token(self) -> str:
        if not self._token or self._clock() >= self._expires_at - 60:
            tokens = refresh_access_token(self.creds, post=self._post)
            self._token = tokens["access_token"]
            self._expires_at = self._clock() + float(tokens.get("expires_in", 3600))
        return self._token

    def get(self, resource: str) -> Dict[str, Any]:
        """GET a Fantasy API resource path, e.g. 'users;use_login=1/games'."""
        sep = "&" if "?" in resource else "?"
        url = f"{API_BASE}/{resource.lstrip('/')}{sep}format=json"
        return self._get(url, self._access_token())


# --- Parsing Yahoo's JSON -------------------------------------------------
# Yahoo's JSON is a literal XML translation: collections are dicts keyed
# "0", "1", ... plus "count", and an entity's fields are split across a list
# of one-key dicts (with stray empty lists). These helpers flatten that.


def merge_fragments(fragments: Any) -> Dict[str, Any]:
    merged: Dict[str, Any] = {}
    if isinstance(fragments, list):
        for item in fragments:
            if isinstance(item, dict):
                merged.update(item)
            elif isinstance(item, list):
                merged.update(merge_fragments(item))
    elif isinstance(fragments, dict):
        merged.update(fragments)
    return merged


def collection_items(collection: Any, key: str) -> List[Any]:
    """Items of a Yahoo collection like {"0": {key: ...}, "count": 1}."""
    if not isinstance(collection, dict):
        return []
    items = []
    for k, v in collection.items():
        if k.isdigit() and isinstance(v, dict) and key in v:
            items.append(v[key])
    return items


@dataclass(frozen=True)
class TeamRef:
    game_code: str
    season: str
    league_id: str
    team_id: str
    team_key: str
    team_name: str
    url: str


def parse_user_teams(data: Dict[str, Any]) -> List[TeamRef]:
    """Parse users;use_login=1/games[;game_keys=...]/teams into TeamRefs."""
    teams: List[TeamRef] = []
    users = data.get("fantasy_content", {}).get("users", {})
    for user in collection_items(users, "user"):
        user_parts = user if isinstance(user, list) else [user]
        games = merge_fragments(user_parts).get("games", {})
        for game in collection_items(games, "game"):
            game_parts = game if isinstance(game, list) else [game]
            game_meta = merge_fragments(game_parts[0]) if game_parts else {}
            sub = merge_fragments(game_parts[1:])
            for team in collection_items(sub.get("teams", {}), "team"):
                meta = merge_fragments(team[0] if isinstance(team, list) and team else team)
                team_key = str(meta.get("team_key", ""))
                parts = team_key.split(".")  # "<game>.l.<league>.t.<team>"
                league_id = parts[2] if len(parts) >= 5 else ""
                teams.append(
                    TeamRef(
                        game_code=str(game_meta.get("code", "")),
                        season=str(game_meta.get("season", "")),
                        league_id=league_id,
                        team_id=str(meta.get("team_id", parts[-1] if parts else "")),
                        team_key=team_key,
                        team_name=str(meta.get("name", "")),
                        url=str(meta.get("url", "")),
                    )
                )
    return teams


def list_my_teams(api: YahooApi, game_codes: Optional[List[str]] = None) -> List[TeamRef]:
    resource = "users;use_login=1/games"
    if game_codes:
        resource += ";game_keys=" + ",".join(game_codes)
    return parse_user_teams(api.get(resource + "/teams"))
