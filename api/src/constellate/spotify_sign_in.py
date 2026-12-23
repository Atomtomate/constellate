"""Sign in to Spotify: ``python -m constellate.spotify_sign_in``, from the directory of ``.env``.

It opens Spotify's consent page and waits for the browser to be sent back to this machine with a
code, which it trades for the tokens the sampler reads. Authorization Code with PKCE: there is no
client secret (``docs/01-data-sources-spotify.md`` §2). Run again, it replaces the sign-in.
"""

import secrets
import sys
import time
import webbrowser
from base64 import urlsafe_b64encode
from datetime import UTC, datetime
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode, urlsplit

from constellate.config import settings
from constellate.spotify_tokens import SIGN_IN_COMMAND, SIGN_IN_LASTS, refusal, sign_in

# Spotify allows a loopback address but not `localhost`; the app's settings must name this one.
REDIRECT_URI = "http://127.0.0.1:8765/callback"
SCOPE = "user-read-playback-state"
WAIT_S = 300


class _Callback(BaseHTTPRequestHandler):
    """Takes the answer the browser is sent back with, and nothing else."""

    # A browser may open a connection and send nothing on it, which would block the wait.
    timeout = 5
    state = ""
    answer: dict[str, str] | None = None

    def do_GET(self) -> None:
        """Keep the answer to this sign-in; one with another ``state`` is not it."""
        url = urlsplit(self.path)
        answer = dict(parse_qsl(url.query))
        if url.path != urlsplit(REDIRECT_URI).path or answer.get("state") != self.state:
            self.send_error(404)
            return
        type(self).answer = answer
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Done. Close this page and go back to the command.")

    def log_message(self, format: str, *args: object) -> None:
        """Print nothing: the request line holds the code."""


def _consent(url: str, state: str) -> dict[str, str] | None:
    """Send the owner to Spotify and return what the browser brings back; None if nothing does."""
    handler = type("Callback", (_Callback,), {"state": state})
    address = urlsplit(REDIRECT_URI)
    with HTTPServer((address.hostname, address.port), handler) as server:
        server.timeout = 1
        print(f"Opening Spotify in the browser. If it does not open, go to:\n{url}")
        webbrowser.open(url)
        until = time.monotonic() + WAIT_S
        while handler.answer is None and time.monotonic() < until:
            server.handle_request()
    return handler.answer


def main() -> int:
    """Sign in and say until when it lasts; returns 1 if it did not work, else 0."""
    client_id = settings.spotify_client_id
    if not client_id:
        print("Not set: CONSTELLATE_SPOTIFY_CLIENT_ID.", file=sys.stderr)
        return 1
    verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(16)
    challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    query = {
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPE,
        "state": state,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
    }
    answer = _consent(f"https://accounts.spotify.com/authorize?{urlencode(query)}", state)
    if answer is None or "code" not in answer:
        why = "no answer came" if answer is None else answer.get("error")
        print(f"Not signed in: {why}. To try again: {SIGN_IN_COMMAND}", file=sys.stderr)
        return 1
    try:
        sign_in(client_id, code=answer["code"], verifier=verifier, redirect_uri=REDIRECT_URI)
    except OSError as error:
        why = refusal(error) if isinstance(error, HTTPError) else type(error).__name__
        print(f"Not signed in: {why}. To try again: {SIGN_IN_COMMAND}", file=sys.stderr)
        return 1
    ends = datetime.now(UTC) + SIGN_IN_LASTS
    print(f"Signed in. This lasts until {ends:%Y-%m-%d}; then run {SIGN_IN_COMMAND} again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
