"""Sign in, sign out, and who am I. Login is the only route here a caller reaches unsigned."""

import datetime as dt
import uuid

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from constellate.api.deps import COOKIE_NAME, CurrentSession, SessionDep
from constellate.api.errors import RESPONSES
from constellate.config import settings
from constellate.services import auth as service

#: Login is open; ``main`` mounts it outside the protected router, which holds the rest.
login_router = APIRouter(tags=["auth"], responses=RESPONSES)
router = APIRouter(tags=["auth"], responses=RESPONSES)


class LoginRequest(BaseModel):
    """The owner password; bounded so a huge body never reaches scrypt."""

    password: str = Field(min_length=1, max_length=256)


class MeResponse(BaseModel):
    """Who the session belongs to."""

    subject: uuid.UUID = Field(description="The signed-in owner's id")


def _cookie_attrs() -> dict:
    return {
        "key": COOKIE_NAME,
        "path": "/",
        "httponly": True,
        "samesite": "lax",
        "secure": settings.cookie_secure,
    }


@login_router.post("/auth/login", status_code=204)
def login(body: LoginRequest, session: SessionDep) -> Response:
    """Exchange the owner password for a session cookie."""
    now = dt.datetime.now(dt.UTC)
    token, expires_at = service.sign_in(session, body.password, now=now)
    response = Response(status_code=204)
    response.set_cookie(
        value=token, max_age=int((expires_at - now).total_seconds()), **_cookie_attrs()
    )
    return response


@router.post("/auth/logout", status_code=204)
def logout(session: SessionDep, current: CurrentSession) -> Response:
    """End this session and clear its cookie."""
    service.sign_out(session, current)
    response = Response(status_code=204)
    response.delete_cookie(**_cookie_attrs())
    return response


@router.get("/me")
def me(current: CurrentSession) -> MeResponse:
    """The signed-in owner."""
    return MeResponse(subject=current.owner_id)
