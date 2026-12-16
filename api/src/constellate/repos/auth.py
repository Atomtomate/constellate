"""Stored sign-in sessions (ADR-0004). Only token hashes pass through here, never a token."""

import datetime as dt
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from constellate.models import AuthSession


def create_session(
    s: Session, *, owner_id: uuid.UUID, token_hash: str, expires_at: dt.datetime
) -> AuthSession:
    """Store a session; a hash already stored is an integrity error, not a second row."""
    row = AuthSession(owner_id=owner_id, token_hash=token_hash, expires_at=expires_at)
    s.add(row)
    s.flush()
    return row


def find_live_session(s: Session, token_hash: str, *, now: dt.datetime) -> AuthSession | None:
    """Return the session with this hash unless it has expired.

    A session is expired from the instant ``expires_at`` is reached, not after it.
    """
    return s.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == token_hash, AuthSession.expires_at > now
        )
    )


def list_sessions(s: Session) -> list[AuthSession]:
    """Every stored session, newest first, expired ones included until they are swept."""
    return list(
        s.scalars(
            select(AuthSession).order_by(AuthSession.created_at.desc(), AuthSession.id.desc())
        )
    )


def delete_session(s: Session, session_id: uuid.UUID) -> bool:
    """Delete one session; false when there was none."""
    return s.execute(delete(AuthSession).where(AuthSession.id == session_id)).rowcount > 0


def delete_all_sessions(s: Session) -> int:
    """Delete every session, returning how many there were."""
    return s.execute(delete(AuthSession)).rowcount


def delete_expired_sessions(s: Session, *, now: dt.datetime) -> int:
    """Delete the sessions expired at ``now``, returning how many."""
    return s.execute(delete(AuthSession).where(AuthSession.expires_at <= now)).rowcount
