import datetime as dt
import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from constellate.repos import auth
from factories import OWNER, T0, make_auth_session

HASH = "a" * 64


def test_create_session_stores_the_hash_and_expiry(session):
    row = auth.create_session(session, owner_id=OWNER, token_hash=HASH, expires_at=T0)
    assert (row.owner_id, row.token_hash, row.expires_at) == (OWNER, HASH, T0)


def test_a_token_hash_is_stored_once(session):
    auth.create_session(session, owner_id=OWNER, token_hash=HASH, expires_at=T0)
    with pytest.raises(IntegrityError):
        auth.create_session(session, owner_id=OWNER, token_hash=HASH, expires_at=T0)


def test_a_session_is_live_until_the_instant_it_expires(session):
    row = make_auth_session(session, token_hash=HASH, expires_at=T0)
    before = T0 - dt.timedelta(microseconds=1)
    assert auth.find_live_session(session, HASH, now=before) is row
    assert auth.find_live_session(session, HASH, now=T0) is None
    assert auth.find_live_session(session, HASH, now=T0 + dt.timedelta(seconds=1)) is None


def test_find_live_session_matches_the_hash_only(session):
    make_auth_session(session, token_hash=HASH)
    assert auth.find_live_session(session, "b" * 64, now=T0) is None


def test_list_sessions_is_newest_first(session):
    rows = [make_auth_session(session) for _ in range(3)]
    session.commit()
    assert auth.list_sessions(session) == rows[::-1]


def test_delete_session_removes_that_one_only(session):
    keep, drop = make_auth_session(session), make_auth_session(session)
    assert auth.delete_session(session, drop.id) is True
    assert auth.delete_session(session, drop.id) is False
    assert auth.delete_session(session, uuid.uuid4()) is False
    assert auth.list_sessions(session) == [keep]


def test_delete_all_sessions_counts_what_it_removed(session):
    make_auth_session(session)
    make_auth_session(session)
    assert auth.delete_all_sessions(session) == 2
    assert auth.list_sessions(session) == []


def test_delete_expired_sessions_keeps_the_live_ones(session):
    live = make_auth_session(session, expires_at=T0 + dt.timedelta(seconds=1))
    make_auth_session(session, expires_at=T0)
    make_auth_session(session, expires_at=T0 - dt.timedelta(days=1))
    assert auth.delete_expired_sessions(session, now=T0) == 2
    assert auth.list_sessions(session) == [live]
