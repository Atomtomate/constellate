"""The owner's Spotify sign-in: the file its tokens live in, and the endpoint that renews them.

A leaf, because the sign-in command writes the file and the sampler renews it. The tokens are in
this file only, never in a table (``docs/02-domain-model.md`` §2) and never in an error's text.
"""

import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# Found as `.env` is, in the directory a command runs in: `api/`. `.gitignore` names it.
TOKEN_FILE = Path(".spotify-tokens.json")
# Counted from the sign-in; renewing the tokens does not extend it.
SIGN_IN_LASTS = timedelta(days=180)
SIGN_IN_COMMAND = "python -m constellate.spotify_sign_in"
_URL = "https://accounts.spotify.com/api/token"
_TIMEOUT_S = 30


def sign_in(client_id: str, *, code: str, verifier: str, redirect_uri: str) -> None:
    """Trade the code the browser brought back for tokens, and store them with today's date."""
    answer = _ask(
        grant_type="authorization_code",
        client_id=client_id,
        code=code,
        code_verifier=verifier,
        redirect_uri=redirect_uri,
    )
    _store(answer, signed_in_at=_now().isoformat())


def access_token(client_id: str) -> str:
    """Return an access token good for one request, renewing the stored one if it is not.

    One caller at a time: a renewal may replace the refresh token, and the old one then stops
    working. Without a sign-in, or once it has lapsed, the error says which command to run. A
    failure that may pass, a 429 or a 5xx, is raised as it came, for the caller to wait out.
    """
    try:
        held = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise RuntimeError(f"not signed in to Spotify: run {SIGN_IN_COMMAND}") from None
    if datetime.fromisoformat(held["expires_at"]) - _now() >= timedelta(minutes=1):
        return held["access_token"]
    try:
        answer = _ask(
            grant_type="refresh_token", client_id=client_id, refresh_token=held["refresh_token"]
        )
    except HTTPError as error:
        if error.code == 429 or error.code >= 500:
            raise
        refused = refusal(error)
        if refused != "HTTP 400, invalid_grant":
            raise RuntimeError(f"Spotify refused the sign-in: {refused}") from None
        signed_in = held["signed_in_at"][:10]
        raise RuntimeError(
            f"the Spotify sign-in of {signed_in} has ended: run {SIGN_IN_COMMAND}"
        ) from None
    # An answer without a new refresh token leaves the old one good.
    _store({**held, **answer}, signed_in_at=held["signed_in_at"])
    return answer["access_token"]


def refusal(error: HTTPError) -> str:
    """A refusal in words safe to show: its status, and Spotify's one-word reason if it gives one.

    The token endpoint's word is ``error`` itself, such as ``invalid_grant``; the API's is inside
    it, as ``reason``, such as ``QUOTA_EXCEEDED``.
    """
    try:
        told = json.load(error)["error"]
        word = told["reason"] if isinstance(told, dict) else told
    except (ValueError, LookupError, TypeError):
        word = ""
    shown = isinstance(word, str) and re.fullmatch("[A-Za-z_]{1,40}", word)
    return f"HTTP {error.code}, {word}" if shown else f"HTTP {error.code}"


def _store(answer: dict[str, Any], *, signed_in_at: str) -> None:
    """Replace the file whole, so a crash leaves the old one or the new one, never half of one."""
    tokens = {
        "access_token": answer["access_token"],
        "refresh_token": answer["refresh_token"],
        "expires_at": (_now() + timedelta(seconds=answer["expires_in"])).isoformat(),
        "signed_in_at": signed_in_at,
    }
    fresh = TOKEN_FILE.with_suffix(".new")
    fresh.touch(mode=0o600)
    fresh.write_text(json.dumps(tokens), encoding="utf-8")
    fresh.replace(TOKEN_FILE)


def _ask(**form: str) -> dict[str, Any]:
    with urlopen(Request(_URL, urlencode(form).encode()), timeout=_TIMEOUT_S) as answer:
        return json.load(answer)


def _now() -> datetime:
    return datetime.now(UTC)
