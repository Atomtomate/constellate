"""FastAPI application.

Wires together the HTTP layer: the error envelope, the request-id middleware, the health
router and sign-in. Every client — the website, any app — reaches the data through this
application's endpoints on equal terms; no client gets privileged access
(see docs/03-architecture.md, "The contract is the only path to data").
"""

from fastapi import APIRouter, Depends, FastAPI

from constellate.api import errors, request_id
from constellate.api.deps import require_session
from constellate.api.routers import auth, health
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
request_id.install(app)

# Public routes are mounted on the app; everything else joins `protected`, so a router added
# later needs a session unless someone moves it out on purpose.
app.include_router(health.router)
app.include_router(auth.login_router)

protected = APIRouter(dependencies=[Depends(require_session)])
protected.include_router(auth.router)
app.include_router(protected)
