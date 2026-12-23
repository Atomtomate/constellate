"""The limit on a request's body, for every route at once."""

from fastapi import FastAPI, HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

#: Room for the longest password, however JSON escapes it.
MAX_BODY_BYTES = 4096


class BodyLimitMiddleware:
    """Pure-ASGI middleware that stops reading a body once it is over ``MAX_BODY_BYTES``.

    Not FastAPI's ``max_body_size``: that answers a request which declares its length in plain
    text and without ``X-Request-ID``, outside the one error envelope. Raised from ``receive``,
    the 413 reaches the app's own handler. It counts what arrives, so a body without a declared
    length is held to the same limit.
    """

    def __init__(self, app: ASGIApp) -> None:
        """Wrap the next ASGI application."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pass the request on with a ``receive`` that counts the body."""
        size = 0

        async def counted() -> Message:
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > MAX_BODY_BYTES:
                raise HTTPException(413, "The request body is too large")
            return message

        await self.app(scope, counted if scope["type"] == "http" else receive, send)


def install(app: FastAPI) -> None:
    """Add the limit. Called once, from ``main``."""
    app.add_middleware(BodyLimitMiddleware)
