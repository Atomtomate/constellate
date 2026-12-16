"""Sign-in: ``auth_session`` (ADR-0004)."""

import datetime as dt

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from constellate.models.base import Base, Owned, OwnerScoped
from constellate.models.types import UtcDateTime


class AuthSession(Owned, OwnerScoped, Base):
    """One signed-in browser or client, stored so it can be listed and revoked.

    Only the SHA-256 hex of the token is kept, never the token, so a copy of the database signs
    nobody in. ``token_hash`` is unique and so indexed; ``expires_at`` is not, since one owner's
    sessions are few enough to scan.
    """

    __tablename__ = "auth_session"

    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[dt.datetime] = mapped_column(UtcDateTime)
