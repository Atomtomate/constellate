import datetime as dt
import uuid

import pytest
from sqlalchemy import select

from constellate import sessions
from constellate.models import AuthSession
from constellate.services import auth
from factories import make_auth_session


@pytest.fixture(autouse=True)
def _store(monkeypatch, session_factory):
    monkeypatch.setattr(sessions, "SessionLocal", session_factory)


def ids(session_factory) -> set[uuid.UUID]:
    with session_factory() as s:
        return set(s.scalars(select(AuthSession.id)))


def test_list_shows_ids_and_states_and_no_hash(session_factory, capsys):
    now = dt.datetime.now(dt.UTC)
    with session_factory() as s:
        live = make_auth_session(s, expires_at=now + dt.timedelta(days=1))
        dead = make_auth_session(s, expires_at=now - dt.timedelta(days=1))
        s.commit()
    assert sessions.main(["list"]) == 0
    out = capsys.readouterr().out
    states = {line.split()[0]: line.split()[-1] for line in out.splitlines()}
    assert states == {str(live.id): "live", str(dead.id): "expired"}
    assert live.token_hash not in out


def test_revoke_removes_one_session(session_factory, capsys):
    with session_factory() as s:
        gone, kept = make_auth_session(s).id, make_auth_session(s).id
        s.commit()
    assert sessions.main(["revoke", str(gone)]) == 0
    assert ids(session_factory) == {kept}


def test_revoke_of_an_unknown_id_exits_1(session_factory, capsys):
    assert sessions.main(["revoke", str(uuid.uuid4())]) == 1
    assert "No session" in capsys.readouterr().err


def test_revoke_all_empties_the_table(session_factory):
    with session_factory() as s:
        make_auth_session(s)
        make_auth_session(s)
        s.commit()
    assert sessions.main(["revoke-all"]) == 0
    assert ids(session_factory) == set()


def test_delete_expired_keeps_live_sessions(session_factory):
    now = dt.datetime.now(dt.UTC)
    with session_factory() as s:
        make_auth_session(s, expires_at=now - dt.timedelta(days=1))
        live = make_auth_session(s, expires_at=now + dt.timedelta(days=1)).id
        s.commit()
    assert sessions.main(["delete-expired"]) == 0
    assert ids(session_factory) == {live}


def test_hash_password_prints_a_string_that_verifies(monkeypatch, capsys):
    monkeypatch.setattr(sessions.getpass, "getpass", lambda prompt: "s3cret")
    monkeypatch.setattr(auth, "_SCRYPT", {"n": 16, "r": 1, "p": 1})
    assert sessions.main(["hash-password"]) == 0
    assert auth._matches("s3cret", capsys.readouterr().out.strip())


def test_hash_password_refuses_when_the_two_entries_differ(monkeypatch, capsys):
    answers = iter(["one", "two"])
    monkeypatch.setattr(sessions.getpass, "getpass", lambda prompt: next(answers))
    assert sessions.main(["hash-password"]) == 1
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("length", [0, auth.PASSWORD_MAX + 1])
def test_hash_password_refuses_what_sign_in_would_refuse(monkeypatch, capsys, length):
    """A hash of a 257-character password was printed, and sign-in then answered 422 to it."""
    monkeypatch.setattr(sessions.getpass, "getpass", lambda prompt: "x" * length)
    assert sessions.main(["hash-password"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "1 to 256" in captured.err
