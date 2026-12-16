"""Shared FastAPI dependencies.

The session dependency is the one all endpoints that touch the database share, and
``require_session`` is what makes an endpoint need a sign-in. ``main`` applies it to a router
every route joins unless it is mounted outside; pagination cursors are added here as they arrive.
"""

import datetime as dt
from typing import Annotated

from fastapi import Depends
from fastapi.security import APIKeyCookie
from sqlalchemy.orm import Session

from constellate.db import get_session
from constellate.models import AuthSession
from constellate.services import auth

#: The session dependency. A router that needs the database declares a parameter of this
#: type; FastAPI injects a request-scoped session from ``db.get_session``.
SessionDep = Annotated[Session, Depends(get_session)]

COOKIE_NAME = "constellate_session"

# auto_error off: a missing cookie must leave as the envelope's 401 via the service, not
# as the framework's own 403. The scheme still reaches the contract.
_cookie = APIKeyCookie(name=COOKIE_NAME, auto_error=False)


def require_session(
    session: SessionDep, token: Annotated[str | None, Depends(_cookie)]
) -> AuthSession:
    """Return the live session the cookie names, or raise ``Unauthenticated`` (a 401)."""
    return auth.authenticate(session, token, now=dt.datetime.now(dt.UTC))


#: The signed-in session; a route that wants to know who is calling declares a parameter of it.
CurrentSession = Annotated[AuthSession, Depends(require_session)]
