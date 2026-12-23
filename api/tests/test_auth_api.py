import asyncio
import datetime as dt
import hashlib
import json
import re
import uuid

import pytest
from fastapi import HTTPException
from pydantic import SecretStr
from sqlalchemy import select

from constellate.api.body_limit import MAX_BODY_BYTES, BodyLimitMiddleware
from constellate.config import settings
from constellate.models import AuthSession
from constellate.services import auth
from factories import OWNER, make_auth_session

PASSWORD = "correct horse"
PUBLIC = {("get", "/health"), ("get", "/health/ready"), ("post", "/auth/login")}


def cheap_hash(password: str) -> str:
    """The service's format with parameters cheap enough to pay in every test."""
    salt = b"0123456789abcdef"
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16, r=1, p=1, dklen=32)
    return f"scrypt:16:1:1:{salt.hex()}:{digest.hex()}"


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(settings, "owner_id", OWNER)
    monkeypatch.setattr(settings, "password_hash", SecretStr(cheap_hash(PASSWORD)))
    monkeypatch.setattr(settings, "cookie_secure", True)


def login(c, password=PASSWORD):
    return c.post("/auth/login", json={"password": password})


def stored(session_factory) -> list[AuthSession]:
    with session_factory() as s:
        return list(s.scalars(select(AuthSession)))


def assert_plain_401(response):
    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "unauthenticated", "message": "Not signed in"},
    }
    assert "www-authenticate" not in response.headers


def test_login_sets_the_session_cookie_with_every_attribute(anon_client, configured):
    response = login(anon_client)
    assert response.status_code == 204
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("constellate_session=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/" in cookie
    assert "Secure" in cookie
    assert f"Max-Age={settings.session_days * 86400}" in cookie


def test_login_cookie_is_not_secure_when_configured_off(anon_client, configured, monkeypatch):
    monkeypatch.setattr(settings, "cookie_secure", False)
    assert "Secure" not in login(anon_client).headers["set-cookie"]


def test_login_cookie_signs_the_next_request_in(anon_client, configured, monkeypatch):
    monkeypatch.setattr(settings, "cookie_secure", False)
    login(anon_client)
    assert anon_client.get("/me").json() == {"subject": str(OWNER)}


def test_only_the_tokens_hash_is_stored(anon_client, configured, session_factory):
    response = login(anon_client)
    token = re.match(r"constellate_session=([^;]+)", response.headers["set-cookie"]).group(1)
    (row,) = stored(session_factory)
    assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert token != row.token_hash


def test_wrong_password_is_the_plain_401(anon_client, configured):
    assert_plain_401(login(anon_client, "nope"))


def test_overlong_password_is_rejected_before_hashing(anon_client, configured):
    assert login(anon_client, "x" * 257).status_code == 422


def test_a_body_over_the_limit_is_a_413_in_the_envelope(anon_client, configured, monkeypatch):
    monkeypatch.setattr(auth, "_matches", lambda *_: pytest.fail("checked"))
    response = login(anon_client, "x" * MAX_BODY_BYTES)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "invalid_request"
    assert "x-request-id" in response.headers


def test_the_body_limit_counts_every_part_of_a_body():
    """Straight at the middleware: the test client sends any body as one part."""

    async def receive():
        return {"type": "http.request", "body": b"x" * 3000, "more_body": True}

    async def reads_two_parts(scope, receive, send):
        await receive()
        await receive()

    with pytest.raises(HTTPException) as refused:
        asyncio.run(BodyLimitMiddleware(reads_two_parts)({"type": "http"}, receive, None))
    assert refused.value.status_code == 413


def test_the_longest_password_fits_the_body_limit(anon_client, configured, monkeypatch):
    """Escaped as JSON allows, a character outside the BMP takes twelve bytes."""
    password = "\U0001f600" * auth.PASSWORD_MAX
    monkeypatch.setattr(settings, "password_hash", SecretStr(cheap_hash(password)))
    assert "\\ud83d" in json.dumps({"password": password})
    response = anon_client.post(
        "/auth/login",
        content=json.dumps({"password": password}),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 204


def test_a_third_password_at_one_time_is_a_409_and_is_not_checked(
    anon_client, configured, monkeypatch
):
    held = 0
    while auth._CHECKS.acquire(blocking=False):
        held += 1
    try:
        with monkeypatch.context() as patch:
            patch.setattr(auth, "_matches", lambda *_: pytest.fail("checked"))
            response = login(anon_client)
    finally:
        auth._CHECKS.release(held)
    assert held == 2
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"
    assert "Try again" in response.json()["error"]["message"]
    assert login(anon_client).status_code == 204


@pytest.mark.parametrize("stored_hash", [cheap_hash("another"), "scrypt:unreadable"])
def test_a_failed_sign_in_leaves_room_for_the_next(
    anon_client, configured, monkeypatch, stored_hash
):
    with monkeypatch.context() as patch:
        patch.setattr(settings, "password_hash", SecretStr(stored_hash))
        for _ in range(3):
            assert login(anon_client).status_code in (401, 500)
    assert login(anon_client).status_code == 204


def test_no_cookie_is_the_plain_401(anon_client):
    assert_plain_401(anon_client.get("/me"))


def test_unknown_token_is_the_plain_401(anon_client):
    anon_client.cookies.set("constellate_session", "never-issued")
    assert_plain_401(anon_client.get("/me"))


def test_expired_session_is_the_plain_401(anon_client, session_factory):
    with session_factory() as s:
        make_auth_session(
            s,
            token_hash=hashlib.sha256(b"old").hexdigest(),
            expires_at=dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1),
        )
        s.commit()
    anon_client.cookies.set("constellate_session", "old")
    assert_plain_401(anon_client.get("/me"))


def test_revoked_session_is_the_plain_401(client, session_factory):
    assert client.get("/me").status_code == 200
    with session_factory() as s:
        auth.revoke_all_sessions(s)
    assert_plain_401(client.get("/me"))


def test_me_names_the_owner(client):
    assert client.get("/me").json() == {"subject": str(OWNER)}


def test_logout_ends_this_session_and_not_another(client, session_factory):
    with session_factory() as s:
        other = make_auth_session(s).id
        s.commit()
    response = client.post("/auth/logout")
    assert response.status_code == 204
    assert "constellate_session=" in response.headers["set-cookie"]
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert [row.id for row in stored(session_factory)] == [other]


def test_login_sweeps_expired_rows(anon_client, configured, session_factory):
    with session_factory() as s:
        make_auth_session(s, expires_at=dt.datetime.now(dt.UTC) - dt.timedelta(days=1))
        live = make_auth_session(s, expires_at=dt.datetime.now(dt.UTC) + dt.timedelta(days=1)).id
        s.commit()
    login(anon_client)
    ids = {row.id for row in stored(session_factory)}
    assert live in ids
    assert len(ids) == 2


@pytest.mark.parametrize("unset", ["owner_id", "password_hash"])
def test_unconfigured_sign_in_is_a_500_that_leaks_nothing(
    anon_client, configured, monkeypatch, unset
):
    monkeypatch.setattr(settings, unset, None)
    response = login(anon_client)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert PASSWORD not in response.text
    assert "scrypt" not in response.text


def test_unreadable_password_hash_is_a_500_and_stays_out_of_the_log(
    anon_client, configured, monkeypatch, caplog
):
    """The parser's own error quotes the part it could not read; chained, it reached the log."""
    monkeypatch.setattr(settings, "password_hash", SecretStr("scrypt:hunter2:1:1:aa:bb"))
    response = login(anon_client)
    assert response.status_code == 500
    assert "hash is unreadable" in caplog.text
    assert "hunter2" not in response.text + caplog.text


def test_hash_password_round_trips_with_real_parameters():
    encoded = auth.hash_password(PASSWORD)
    assert encoded.startswith("scrypt:16384:8:5:")
    assert auth._matches(PASSWORD, encoded)
    assert not auth._matches("other", encoded)


def test_every_operation_but_the_public_ones_answers_401_to_an_anonymous_caller(anon_client):
    from constellate.main import app

    checked = 0
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            if (method, path) in PUBLIC:
                continue
            url = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)
            response = anon_client.request(method, url, json={})
            assert response.status_code == 401, (method, path)
            checked += 1
    assert checked >= 2


def test_no_answer_behind_the_session_is_kept_by_the_browser(client):
    """A route added later that needs a body or a stored row is given one here."""
    from constellate.main import app

    # Signing out ends the session the other calls need, so it goes last.
    operations = sorted(
        (path == "/auth/logout", method, path)
        for path, methods in app.openapi()["paths"].items()
        for method in methods
        if (method, path) not in PUBLIC
    )
    assert operations[-1][0]
    for _, method, path in operations:
        response = client.request(method, path)
        assert response.status_code < 400, (method, path, response.text)
        assert response.headers.get("cache-control") == "no-store", (method, path)
