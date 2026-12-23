"""Tests for the poller entry point, ``python -m constellate.poll``.

The first two run the command as a subprocess so ``__name__`` is ``"__main__"``, as it is when the
scheduler fires it: that is the one context in which a logger named by ``__name__`` would be no
child of the ``constellate`` logger and the promised line would be dropped.
"""

import logging
import subprocess
import sys
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select

from constellate import poll
from constellate.config import settings
from constellate.domain.draft import Batch, DraftEvent
from constellate.domain.vocab import DurationBasis
from constellate.logging_config import ConstellateFormatter
from constellate.models import Observation
from factories import OWNER


@pytest.fixture(scope="module")
def poll_run() -> subprocess.CompletedProcess[str]:
    """One run of the command for the module's tests to read."""
    return subprocess.run(
        [sys.executable, "-m", "constellate.poll"], capture_output=True, text=True, check=False
    )


def test_poll_emits_the_no_source_line(poll_run):
    assert "poll: no sources configured" in poll_run.stdout


def test_poll_exits_zero(poll_run):
    assert poll_run.returncode == 0


# In-process from here, on the test database. The keys are real sources' because `ingest` places
# every key in a stream; none of their adapters is used.
A, B, C = "lastfm-scrobbles", "spotify-poller", "youtube-extension"
SECRET = "0123456789abcdef"


class FakeSource:
    """An adapter that yields one batch per cursor it is given, then runs ``then``."""

    def __init__(self, key, cursors=(None,), then=None):
        self.key, self.service = key, "youtube" if key == C else "spotify"
        self.cursors, self.then, self.cursors_seen = cursors, then, []

    def fetch(self, cursor=None):
        self.cursors_seen.append(cursor)
        for number, stored in enumerate(self.cursors):
            draft = DraftEvent(
                source=self.key,
                record_key=f"{self.key}:{number}",
                item_ref=None,
                item_hint=None,
                started_at=datetime(2026, 1, 1 + number, tzinfo=UTC),
                duration_ms=None,
                duration_basis=DurationBasis.START_ONLY,
                raw={},
            )
            yield Batch((draft,), cursor=stored)
        if self.then is not None:
            self.then()


@pytest.fixture
def log(monkeypatch, session_factory, caplog):
    """Wire the command to the test database; the log as the installed formatter prints it."""
    monkeypatch.setattr(settings, "owner_id", OWNER)
    monkeypatch.setattr(poll, "SessionLocal", session_factory)
    monkeypatch.setattr(poll, "configure_logging", lambda: None)
    caplog.handler.setFormatter(ConstellateFormatter())
    caplog.set_level(logging.INFO, logger="constellate.poll")
    return caplog


def register(monkeypatch, **builders):
    monkeypatch.setattr(poll, "SOURCES", builders)


def listed(client):
    return {s["key"]: s for s in client.get("/sources").json()["items"]}


def fails():
    raise ValueError(f"GET /?api_key={SECRET} refused")


def fails_in_its_own_words():
    try:
        fails()
    except ValueError:
        raise RuntimeError("the service refused the request")  # noqa: B904  (the chain is the point)


def test_every_source_runs_once_and_the_exit_code_is_zero(monkeypatch, client, log):
    register(monkeypatch, **{A: lambda: FakeSource(A), C: lambda: FakeSource(C)})
    assert poll.main() == 0
    shown = listed(client)
    assert {k: len(s["recent_runs"]) for k, s in shown.items()} == {A: 1, C: 1}
    assert {s["last_run"]["outcome"] for s in shown.values()} == {"ok"}
    assert f"poll: {A}: ok; new 1" in log.text


def test_an_unconfigured_source_is_named_leaves_no_row_and_is_no_failure(monkeypatch, client, log):
    register(monkeypatch, **{A: lambda: None, C: lambda: FakeSource(C)})
    assert poll.main() == 0
    assert list(listed(client)) == [C]
    assert f"poll: {A}: not configured" in log.text


@pytest.mark.parametrize(
    "broken", [lambda: FakeSource(B, then=fails), fails], ids=["fetching", "building"]
)
def test_a_failing_source_does_not_stop_the_next_and_the_exit_code_is_one(
    monkeypatch, client, log, broken
):
    register(monkeypatch, **{B: broken, A: lambda: FakeSource(A)})
    assert poll.main() == 1
    assert listed(client)[A]["last_run"]["outcome"] == "ok"
    assert f"poll: {B}:" in log.text


def test_a_source_failing_after_its_first_batch_keeps_it_and_the_next_run_gets_its_cursor(
    monkeypatch, client, session_factory, log
):
    source = FakeSource(A, cursors=({"from": 1},), then=fails)
    register(monkeypatch, **{A: lambda: source})
    assert (poll.main(), poll.main()) == (1, 1)
    assert source.cursors_seen == [None, {"from": 1}]
    with session_factory() as s:
        assert s.scalar(select(func.count()).select_from(Observation)) == 1
    assert listed(client)[A]["last_run"]["outcome"] == "failed"


@pytest.mark.parametrize(
    "broken",
    [
        lambda: FakeSource(A, then=fails),
        fails,
        lambda: FakeSource(A, then=fails_in_its_own_words),
    ],
    ids=["fetching", "building", "hidden-context"],
)
def test_a_secret_in_a_failure_reaches_neither_sources_nor_the_log(
    monkeypatch, client, log, broken
):
    register(monkeypatch, **{A: broken})
    assert poll.main() == 1
    assert SECRET not in client.get("/sources").text + log.text
    assert "in fails" in log.text  # where it failed is still told


def test_a_runtime_error_reaches_sources_in_its_own_words(monkeypatch, client, log):
    register(monkeypatch, **{A: lambda: FakeSource(A, then=fails_in_its_own_words)})
    poll.main()
    run = listed(client)[A]["last_run"]
    assert run["error"] == "RuntimeError: the service refused the request"
