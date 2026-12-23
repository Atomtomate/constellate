"""Sign-in with stored sessions (ADR-0004), knowing nothing of HTTP or cookies."""

import datetime as dt
import hashlib
import hmac
import secrets
import threading
import unicodedata
import uuid

from sqlalchemy.orm import Session

from constellate.config import settings
from constellate.models import AuthSession
from constellate.repos import auth as repo
from constellate.services.errors import Conflict, Unauthenticated

#: Longer is refused both at sign-in and when a hash is made, so no hash locks its owner out.
PASSWORD_MAX = 256

_SCRYPT = {"n": 2**14, "r": 8, "p": 5}

# One permit per password being checked. A check is slow on purpose and holds a worker thread, so
# a sign-in past these is refused at once: one that waited would hold a thread as well.
_CHECKS = threading.BoundedSemaphore(2)


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32)


def hash_password(password: str) -> str:
    """Encode a password as ``scrypt:n:r:p:salt:hash`` (hex), the form ``password_hash`` holds."""
    if not 0 < len(password) <= PASSWORD_MAX:
        raise ValueError(f"a password has 1 to {PASSWORD_MAX} characters")
    if any(unicodedata.category(c) == "Cc" for c in password):
        raise ValueError(
            "a password holds no control character, which some consoles type for a paste"
        )
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, **_SCRYPT)
    params = ":".join(str(_SCRYPT[k]) for k in ("n", "r", "p"))
    return f"scrypt:{params}:{salt.hex()}:{digest.hex()}"


def _matches(password: str, encoded: str) -> bool:
    """Compare against an encoded hash, reading its own parameters; malformed raises."""
    scheme, n, r, p, salt, digest = encoded.split(":")
    if scheme != "scrypt":
        raise ValueError("unknown scheme")
    expected = bytes.fromhex(digest)
    actual = _scrypt(password, bytes.fromhex(salt), int(n), int(r), int(p))
    return hmac.compare_digest(actual, expected)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def sign_in(s: Session, password: str, *, now: dt.datetime) -> tuple[str, dt.datetime]:
    """Exchange the owner password for a new session's token and its fixed expiry.

    Raises ``RuntimeError`` (a 500, never a 401) when the password hash or owner is not
    configured or the hash is unreadable: that is the operator's fault, not the caller's.
    Raises ``Conflict``, checking nothing, while two other passwords are being checked.
    Expired rows are swept here, so the table needs no job of its own.
    """
    owner_id, configured = settings.owner_id, settings.password_hash
    if owner_id is None or configured is None:
        raise RuntimeError("sign-in is not configured: owner id or password hash is unset")
    if not _CHECKS.acquire(blocking=False):
        raise Conflict("Another sign-in is being checked. Try again.")
    try:
        ok = _matches(password, configured.get_secret_value())
    except ValueError:
        # from None: a parse error quotes what it could not read, which would put part of the
        # configured hash in the log.
        raise RuntimeError("sign-in is not configured: the password hash is unreadable") from None
    finally:
        _CHECKS.release()
    if not ok:
        raise Unauthenticated("Not signed in")
    repo.delete_expired_sessions(s, now=now)
    token = secrets.token_urlsafe(32)
    expires_at = now + dt.timedelta(days=settings.session_days)
    repo.create_session(s, owner_id=owner_id, token_hash=_token_hash(token), expires_at=expires_at)
    s.commit()
    return token, expires_at


def authenticate(s: Session, token: str | None, *, now: dt.datetime) -> AuthSession:
    """Return the live session this token opens, or raise ``Unauthenticated``."""
    row = repo.find_live_session(s, _token_hash(token), now=now) if token else None
    if row is None:
        raise Unauthenticated("Not signed in")
    return row


def list_sessions(s: Session) -> list[AuthSession]:
    """Every stored session, newest first."""
    return repo.list_sessions(s)


def revoke_session(s: Session, session_id: uuid.UUID) -> bool:
    """End one session by id; false when there was none."""
    found = repo.delete_session(s, session_id)
    s.commit()
    return found


def revoke_all_sessions(s: Session) -> int:
    """End every session, returning how many."""
    count = repo.delete_all_sessions(s)
    s.commit()
    return count


def delete_expired_sessions(s: Session, *, now: dt.datetime) -> int:
    """Remove the sessions already expired at ``now``, returning how many."""
    count = repo.delete_expired_sessions(s, now=now)
    s.commit()
    return count
