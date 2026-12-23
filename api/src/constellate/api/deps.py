"""Shared FastAPI dependencies.

The database session all endpoints share, ``require_session``, which makes an endpoint need a
sign-in, ``no_store``, which keeps its answer out of the browser's cache, and the query
parameters the reads of the log share.
"""

import datetime as dt
from typing import Annotated

from fastapi import Depends, Query, Response
from fastapi.security import APIKeyCookie
from sqlalchemy.orm import Session

from constellate.db import get_session
from constellate.domain.vocab import ItemKind
from constellate.models import AuthSession
from constellate.services import auth
from constellate.services.events import EventFilter, event_filter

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

#: What an answer behind the session carries, so the browser keeps no copy past the sign-out.
NO_STORE = {"Cache-Control": "no-store"}


def no_store(response: Response) -> None:
    """Send ``NO_STORE`` with the endpoint's answer.

    FastAPI drops it when the endpoint returns a ``Response`` of its own, which then has to
    carry ``NO_STORE`` itself.
    """
    response.headers.update(NO_STORE)


def log_filter(
    since: Annotated[
        dt.date | None,
        Query(description="First local day, inclusive, in the configured zone (1900 to 2999)."),
    ] = None,
    until: Annotated[
        dt.date | None,
        Query(description="Last local day, inclusive, in the configured zone; not before `since`."),
    ] = None,
    service: Annotated[
        str | None,
        Query(
            pattern=r"^[a-z][a-z0-9_-]{0,31}$",
            description="Keep one service's events, such as `spotify`; events with no item stay.",
        ),
    ] = None,
    kind: Annotated[
        ItemKind | None,
        Query(description="Keep events of items of this kind; events with no item are dropped."),
    ] = None,
) -> EventFilter:
    """Read the filter every read of the log takes, so they all spell it alike."""
    return event_filter(since=since, until=until, service=service, kind=kind)


FilterDep = Annotated[EventFilter, Depends(log_filter)]
LimitParam = Annotated[int, Query(ge=1, le=200, description="Rows to return, at most 200.")]
