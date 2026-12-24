"""Test fixtures — see ``api/tests/CLAUDE.md`` for why the suite runs on both backends.

The model-built fixtures (``_pg_database``, ``engine``, ``session_factory``,
``session``, ``session_override``) live here. The app-dependent fixtures (``anon_client``,
``client``) follow below them.
"""

import datetime as dt
import os
import uuid
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool, StaticPool

TEST_DATABASE_URL = os.environ.get("CONSTELLATE_TEST_DATABASE_URL", "sqlite://")
#: Printed by the guard below. The dev Postgres lives in the compose service, so the
#: bare createdb a reader would otherwise try is not on PATH.
CREATEDB = "docker compose exec db createdb -U constellate constellate_test"

#: The database this run actually uses. On Postgres, a unique
#: ``constellate_<8hex>_test`` name, chosen here — before ``constellate.db`` is
#: imported below and builds its engine from ``CONSTELLATE_DATABASE_URL`` at module
#: scope — so the production engine points at the same per-run database
#: ``_pg_database`` provisions, rather than at the configured URL.
_RUN_DATABASE_URL = make_url(TEST_DATABASE_URL)
if _RUN_DATABASE_URL.get_backend_name() != "sqlite":
    _RUN_DATABASE_URL = _RUN_DATABASE_URL.set(database=f"constellate_{uuid.uuid4().hex[:8]}_test")
os.environ["CONSTELLATE_DATABASE_URL"] = _RUN_DATABASE_URL.render_as_string(hide_password=False)

# Empty, because in the owner's checkout `.env` holds a real key and no test may call YouTube.
os.environ["CONSTELLATE_YOUTUBE_API_KEY"] = ""

# Late import: setting CONSTELLATE_DATABASE_URL above must happen first so the
# module-scope engine in db.py is built against the per-run URL, not the configured one.
from constellate.db import get_session  # noqa: E402
from constellate.models import Base  # noqa: E402


def is_disposable(url_string: str) -> bool:
    """Whether the suite may act on the database this URL names.

    An allow-list, not a deny-list: the danger is any database someone else owns, and a
    deny-list would have to know all of them. In-memory SQLite is the one exemption,
    having nothing to lose — and it is recognised by backend, not by an empty database
    name, because an empty name on a server URL is not "no database": libpq defaults it
    to the user, which here is ``constellate``, the database this guard exists to
    protect.
    """
    url = make_url(url_string)
    database = url.database or ""
    if url.get_backend_name() == "sqlite" and database in ("", ":memory:"):
        return True
    return database.endswith("_test")


@pytest.fixture(scope="session", autouse=True)
def _pg_database() -> URL:
    """Create a fresh per-session Postgres database; pass the SQLite URL through unchanged.

    Autouse: the run's database must exist before *any* test can reach it, not only the
    ones that request this fixture through ``engine``. ``test_db_engine.py`` connects
    through ``constellate.db.engine`` directly and requests no fixture of its own —
    without ``autouse``, it would only pass when an earlier test happened to run first.

    For SQLite, yields the configured URL unchanged — in-memory SQLite is self-contained
    and needs no provisioning. For Postgres, provisions ``constellate_<random>_test``,
    yields its connection URL, then drops the database in the finally block regardless
    of session outcome so the server stays clean across concurrent runs.
    """
    if not is_disposable(TEST_DATABASE_URL):
        named = make_url(TEST_DATABASE_URL).database or "<unset>"
        raise RuntimeError(
            f"CONSTELLATE_TEST_DATABASE_URL names {named!r}, which is not a disposable "
            f"test database. Use one whose name ends in '_test': {CREATEDB}"
        )

    if _RUN_DATABASE_URL.get_backend_name() == "sqlite":
        yield _RUN_DATABASE_URL
        return

    db_name = _RUN_DATABASE_URL.database
    maint_eng = create_engine(TEST_DATABASE_URL, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    with maint_eng.connect() as conn:
        conn.execute(text(f"CREATE DATABASE {db_name}"))

    try:
        yield _RUN_DATABASE_URL
    finally:
        with maint_eng.connect() as conn:
            # Stray connections of our own are ended here, not by WITH (FORCE): that fails when an
            # autovacuum worker is in the database, which this role may not end and a plain DROP
            # asks to leave.
            conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
                    " WHERE datname = :name AND usename = current_user"
                ),
                {"name": db_name},
            )
            conn.execute(text(f"DROP DATABASE {db_name}"))


def _sqlite_timezone(name: str | None, value: str | None) -> str | None:
    """Postgres's ``timezone(name, timestamptz)``: stored UTC text in, local wall-clock text out."""
    if name is None or value is None:
        return None
    instant = dt.datetime.fromisoformat(value).replace(tzinfo=dt.UTC)
    return instant.astimezone(ZoneInfo(name)).replace(tzinfo=None).isoformat(sep=" ")


@pytest.fixture
def engine(_pg_database: URL):
    """Wipe and re-create the schema in the provisioned database for one test."""
    kwargs: dict = {}
    if _pg_database.get_backend_name() == "sqlite":
        kwargs = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
    eng = create_engine(_pg_database, **kwargs)
    if eng.dialect.name == "sqlite":
        # SQLite ignores foreign keys unless asked, which would leave RESTRICT and CASCADE
        # untested on the backend the hook runs.
        event.listen(eng, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
        # The local day is ``date(timezone(zone, started_at))``, which SQLite has no
        # ``timezone`` for: this is one, so the reads run on the backend the hook runs.
        event.listen(
            eng,
            "connect",
            lambda conn, _: conn.create_function("timezone", 2, _sqlite_timezone),
        )
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def session_factory(engine):
    """A sessionmaker bound to the test engine."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def session(session_factory):
    """A session on the test engine; like production's, it does not commit."""
    with session_factory() as s:
        yield s


@pytest.fixture
def session_override(session_factory):
    """Point the app at the test database for the length of one test.

    Imports ``constellate.main`` lazily to keep collection healthy if the app module
    fails to import (an import error in a test body is a failure; one in a fixture used
    by every test is a collection error). Tests that use this fixture require it.
    """
    from constellate.main import app

    def override():
        # Mirrors production: no commit here, so a write path that forgets to
        # commit fails a test instead of passing on the fixture's goodwill.
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = override
    yield
    app.dependency_overrides.clear()


#: The token the ``client`` fixture's stored session answers to.
CLIENT_TOKEN = "test-session-token"


@pytest.fixture
def anon_client(session_override):
    """A test client wired to the test database that carries no session cookie.

    Uses ``session_override`` so every request shares the test engine's schema, and goes
    through the whole app (middleware, error handlers) rather than a stripped-down one.
    """
    from fastapi.testclient import TestClient

    from constellate.main import app

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def client(session_override, session_factory):
    """A signed-in client: a live session is stored directly, not bought with a scrypt call."""
    import datetime as dt
    import hashlib

    from fastapi.testclient import TestClient

    from constellate.main import app
    from factories import OWNER, make_auth_session

    with session_factory() as s:
        make_auth_session(
            s,
            owner_id=OWNER,
            token_hash=hashlib.sha256(CLIENT_TOKEN.encode()).hexdigest(),
            expires_at=dt.datetime.now(dt.UTC) + dt.timedelta(days=1),
        )
        s.commit()
    with TestClient(
        app, raise_server_exceptions=False, cookies={"constellate_session": CLIENT_TOKEN}
    ) as c:
        yield c
