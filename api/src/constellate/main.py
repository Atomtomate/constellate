"""FastAPI application.

Wires together the HTTP layer: the error envelope, the body limit, the request-id middleware,
the health router, sign-in and the read side of the log. Every client — the website, any app —
reaches the data through this application's endpoints on equal terms; no client gets privileged
access (see docs/03-architecture.md, "The contract is the only path to data").
"""

from fastapi import APIRouter, Depends, FastAPI

from constellate.api import body_limit, errors, request_id
from constellate.api.deps import no_store, require_session
from constellate.api.routers import auth, events, health, sources, totals
from constellate.logging_config import configure_logging

configure_logging()

# The one constant behind root_path and the contract's servers entry; docs/03's "One origin"
# says why those two and the proxy must agree.
_ROOT_PATH = "/api"

app = FastAPI(
    title="Constellate",
    version="0.1.0",
    root_path=_ROOT_PATH,
    servers=[{"url": _ROOT_PATH}],
    description=(
        "Activity log and atlas. Every client — the website, any app — consumes this "
        "contract on equal terms; no client gets privileged access to the data. "
        "See docs/03-architecture.md."
    ),
)

errors.install(app)
body_limit.install(app)
request_id.install(app)

# Public routes are mounted on the app; everything else joins `protected`, so a router added
# later needs a session unless someone moves it out on purpose.
app.include_router(health.router)
app.include_router(auth.login_router)

protected = APIRouter(dependencies=[Depends(require_session), Depends(no_store)])
protected.include_router(auth.router)
protected.include_router(events.router)
protected.include_router(totals.router)
protected.include_router(sources.router)
app.include_router(protected)
