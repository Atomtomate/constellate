"""Tests for the Spotify sign-in: the command, the token file, and how a token is renewed."""

import io
import json
from base64 import urlsafe_b64encode
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlsplit

import pytest

from constellate import spotify_sign_in, spotify_tokens
from constellate.config import settings
from constellate.spotify_tokens import SIGN_IN_COMMAND, TOKEN_FILE, access_token


@pytest.fixture
def accounts(monkeypatch, tmp_path):
    """Spotify's token endpoint, and a directory of the test's own for the token file."""

    def urlopen(request, timeout):
        urlopen.forms.append(dict(parse_qsl(request.data.decode())))
        if isinstance(urlopen.answer, Exception):
            raise urlopen.answer
        return io.BytesIO(json.dumps({"expires_in": 3600, **urlopen.answer}).encode())

    urlopen.forms, urlopen.answer = [], {"access_token": "at-1", "refresh_token": "rt-1"}
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(spotify_tokens, "urlopen", urlopen)
    return urlopen


def refused(word, code=400):
    body = io.BytesIO(json.dumps({"error": word, "error_description": "rt-1"}).encode())
    return HTTPError("https://spotify.invalid", code, "", {}, body)


def hold(minutes):
    """Store a sign-in of 2026-01-01 whose access token is good for this long."""
    expires_at = (datetime.now(UTC) + timedelta(minutes=minutes)).isoformat()
    held = {"access_token": "at-0", "refresh_token": "rt-0", "expires_at": expires_at}
    TOKEN_FILE.write_text(json.dumps({**held, "signed_in_at": "2026-01-01T00:00:00+00:00"}))


def test_a_token_still_good_is_used_as_it_is(accounts):
    hold(minutes=2)
    assert access_token("client") == "at-0"
    assert accounts.forms == []


@pytest.mark.parametrize(("sent", "kept"), [({"refresh_token": "rt-1"}, "rt-1"), ({}, "rt-0")])
def test_a_renewal_stores_the_new_tokens_and_keeps_the_day_of_the_sign_in(accounts, sent, kept):
    hold(minutes=0.5)
    accounts.answer = {"access_token": "at-1", **sent}
    assert [access_token("client") for _ in range(2)] == ["at-1", "at-1"]
    form = {"grant_type": "refresh_token", "client_id": "client", "refresh_token": "rt-0"}
    assert accounts.forms == [form]
    held = json.loads(TOKEN_FILE.read_text())
    assert (held["refresh_token"], held["signed_in_at"][:10]) == (kept, "2026-01-01")
    assert [path.name for path in TOKEN_FILE.absolute().parent.iterdir()] == [TOKEN_FILE.name]


@pytest.mark.parametrize(
    ("answer", "said"),
    [
        (refused("invalid_grant"), "the Spotify sign-in of 2026-01-01 has ended: run {command}"),
        (refused("invalid_client"), "Spotify refused the sign-in: HTTP 400, invalid_client"),
        (refused("rt-0"), "Spotify refused the sign-in: HTTP 400"),
    ],
    ids=["lapsed", "client", "no-word"],
)
def test_a_refused_renewal_says_what_to_do_and_leaves_the_file(accounts, answer, said):
    hold(minutes=0)
    before, accounts.answer = TOKEN_FILE.read_text(), answer
    with pytest.raises(RuntimeError) as error:
        access_token("client")
    assert str(error.value) == said.format(command=SIGN_IN_COMMAND)
    assert TOKEN_FILE.read_text() == before


@pytest.mark.parametrize("code", [429, 503])
def test_a_renewal_that_may_yet_work_is_left_to_the_caller(accounts, code):
    hold(minutes=0)
    accounts.answer = refused("rt-0", code)
    with pytest.raises(HTTPError):
        access_token("client")


def test_without_a_sign_in_the_error_names_the_command(accounts):
    with pytest.raises(RuntimeError, match=f"not signed in to Spotify: run {SIGN_IN_COMMAND}"):
        access_token("client")


class Browser:
    """The owner's browser, opened on the consent page: each path it is given is one request back.

    It stands in for the server and its socket too, so no test opens a port.
    """

    def __init__(self, *paths):
        self.paths, self.replies = list(paths), b""

    def open(self, url):
        self.consent = dict(parse_qsl(urlsplit(url).query))

    def serve(self, address, handler):
        self.address, self.handler = address, handler
        return nullcontext(self)

    def handle_request(self):
        path = self.paths.pop(0).format(state=self.consent["state"])
        self.request = f"GET {path} HTTP/1.1\r\n\r\n".encode()
        self.handler(self, ("127.0.0.1", 1), self)

    def makefile(self, *_):
        return io.BytesIO(self.request)

    def settimeout(self, _):
        pass

    def sendall(self, data):
        self.replies += data


@pytest.fixture
def sign_in(monkeypatch, accounts):
    """Run the command with a browser that brings these paths back; the browser and exit code."""

    def run(*paths):
        browser = Browser(*paths)
        monkeypatch.setattr(settings, "spotify_client_id", "client")
        monkeypatch.setattr(spotify_sign_in, "webbrowser", browser)
        monkeypatch.setattr(spotify_sign_in, "HTTPServer", browser.serve)
        return browser, spotify_sign_in.main()

    return run


def test_signing_in_stores_the_tokens_and_says_until_when(sign_in, accounts, capsys):
    forged, answer = "/callback?code=x&state=forged", "/callback?code=c&state={state}"
    browser, code = sign_in("/other?code=x&state={state}", forged, answer)
    assert (code, browser.address) == (0, ("127.0.0.1", 8765))
    assert [browser.replies.count(b"HTTP/1.0 %d" % status) for status in (404, 200)] == [2, 1]
    (form,), asked = accounts.forms, browser.consent
    assert (form["code"], form["client_id"], asked["client_id"]) == ("c", "client", "client")
    assert form["redirect_uri"] == asked["redirect_uri"] == "http://127.0.0.1:8765/callback"
    proof = urlsafe_b64encode(sha256(form["code_verifier"].encode()).digest()).decode()
    assert asked["code_challenge"] == proof.rstrip("=")
    assert (asked["code_challenge_method"], asked["scope"]) == ("S256", "user-read-playback-state")
    held = json.loads(TOKEN_FILE.read_text())
    assert (held["access_token"], held["refresh_token"]) == ("at-1", "rt-1")
    said = capsys.readouterr().out
    assert f"until {datetime.now(UTC) + timedelta(days=180):%Y-%m-%d}" in said
    assert "at-1" not in said and "rt-1" not in said


@pytest.mark.parametrize(
    ("paths", "answer", "said"),
    [
        (["/callback?error=access_denied&state={state}"], None, "access_denied"),
        (["/callback?code=c&state={state}"], refused("invalid_grant"), "HTTP 400, invalid_grant"),
        (["/callback?code=c&state={state}"], URLError("rt-1"), "URLError."),
        ([], None, "no answer came"),
    ],
    ids=["denied", "refused", "unreachable", "no-answer"],
)
def test_a_sign_in_that_fails_says_why_and_stores_nothing(
    sign_in, accounts, monkeypatch, capsys, paths, answer, said
):
    accounts.answer = answer
    if not paths:
        monkeypatch.setattr(spotify_sign_in, "WAIT_S", 0)
    assert sign_in(*paths)[1] == 1
    assert said in capsys.readouterr().err
    assert not TOKEN_FILE.exists()


def test_without_a_client_id_the_command_names_the_setting(capsys):
    assert spotify_sign_in.main() == 1
    assert "CONSTELLATE_SPOTIFY_CLIENT_ID" in capsys.readouterr().err
