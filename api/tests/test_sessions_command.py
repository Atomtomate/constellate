import datetime as dt
import io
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


def stdin(monkeypatch, data: bytes = b"", *, tty: bool = False) -> None:
    stream = io.TextIOWrapper(io.BytesIO(data), encoding="cp1252")
    stream.isatty = lambda: tty
    monkeypatch.setattr(sessions.sys, "stdin", stream)


def types(monkeypatch, *answers: str) -> None:
    given = iter(answers)
    stdin(monkeypatch, tty=True)
    monkeypatch.setattr(sessions.getpass, "getpass", lambda prompt: next(given))


def test_hash_password_prints_a_string_that_verifies(monkeypatch, capsys):
    types(monkeypatch, "s3cret", "s3cret")
    monkeypatch.setattr(auth, "_SCRYPT", {"n": 16, "r": 1, "p": 1})
    assert sessions.main(["hash-password"]) == 0
    assert auth._matches("s3cret", capsys.readouterr().out.strip())


def test_hash_password_refuses_when_the_two_entries_differ(monkeypatch, capsys):
    types(monkeypatch, "one", "two")
    assert sessions.main(["hash-password"]) == 1
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("length", [0, auth.PASSWORD_MAX + 1])
def test_hash_password_refuses_what_sign_in_would_refuse(monkeypatch, capsys, length):
    """A hash of a 257-character password was printed, and sign-in then answered 422 to it."""
    types(monkeypatch, "x" * length, "x" * length)
    assert sessions.main(["hash-password"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "1 to 256" in captured.err


def test_hash_password_refuses_a_control_character_and_quotes_nothing(monkeypatch, capsys):
    """Some consoles hand over Ctrl+V as one character instead of pasting."""
    types(monkeypatch, "s3cret\x16", "s3cret\x16")
    assert sessions.main(["hash-password"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "control character" in captured.err
    assert "s3cret" not in captured.err and "\x16" not in captured.err


def test_hash_password_says_how_many_characters_it_read(monkeypatch, capsys):
    types(monkeypatch, "s3cret", "s3cret")
    monkeypatch.setattr(auth, "_SCRYPT", {"n": 16, "r": 1, "p": 1})
    assert sessions.main(["hash-password"]) == 0
    captured = capsys.readouterr()
    assert "Read 6 character(s)." in captured.err
    assert captured.out.startswith("scrypt:")


@pytest.mark.parametrize("sent", ["pässword\n", "pässword\r\n", "pässword", "\ufeffpässword\r\n"])
def test_hash_password_reads_a_piped_line_without_prompting(monkeypatch, capsys, sent):
    """It waited on the console for ever; a cp1252 reading would hash another password."""
    stdin(monkeypatch, sent.encode())
    monkeypatch.setattr(sessions.getpass, "getpass", lambda prompt: pytest.fail("prompted"))
    monkeypatch.setattr(auth, "_SCRYPT", {"n": 16, "r": 1, "p": 1})
    assert sessions.main(["hash-password"]) == 0
    assert auth._matches("pässword", capsys.readouterr().out.strip())


@pytest.mark.parametrize("sent", [b"", b"\n", b"s3cr\xe4t\n", b"p?ssword\r\n", b"s3cret \r\n"])
def test_hash_password_refuses_a_pipe_the_shell_may_have_changed(monkeypatch, capsys, sent):
    """PowerShell piped ``pässword`` as ``p?ssword`` and cmd added a space, both hashed happily."""
    stdin(monkeypatch, sent)
    assert sessions.main(["hash-password"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Refused" in captured.err
    assert "0xe4" not in captured.err
