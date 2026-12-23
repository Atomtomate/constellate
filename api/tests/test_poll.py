"""Tests for the poller entry point, ``python -m constellate.poll``.

The first two run the command as a subprocess so ``__name__`` is ``"__main__"``, as it is when the
scheduler fires it: that is the one context in which a logger named by ``__name__`` would be no
child of the ``constellate`` logger and the promised line would be dropped.
"""

import logging
import subprocess
import sys
from contextlib import nullcontext
from datetime import UTC, datetime

import pytest
from pydantic import SecretStr
from sqlalchemy import func, select

from constellate import poll
from constellate.config import settings
from constellate.domain.draft import Batch, DraftEvent
from constellate.domain.vocab import DurationBasis
from constellate.logging_config import ConstellateFormatter
from constellate.models import Observation
from constellate.services import polling
from factories import OWNER


@pytest.fixture(scope="module")
def poll_run(tmp_path_factory) -> subprocess.CompletedProcess[str]:
    """One run of the command, where no ``.env`` can hand it the key of a real service."""
    return subprocess.run(
        [sys.executable, "-m", "constellate.poll"],
        cwd=tmp_path_factory.mktemp("no_env"),
        capture_output=True,
        text=True,
        check=False,
    )


def test_poll_says_which_setting_a_source_lacks(poll_run):
    skipped = "poll: spotify-poller: skipped, not set: CONSTELLATE_SPOTIFY_CLIENT_ID"
    assert skipped in poll_run.stdout


def test_poll_exits_zero(poll_run):
    assert poll_run.returncode == 0


# In-process from here, on the test database. The keys are real sources' because `ingest` places
# every key in a stream; none of their adapters is used.
A, B, C = "lastfm-scrobbles", "spotify-poller", "youtube-extension"
SECRET = "0123456789abcdef"


class FakeSource:
    """An adapter's class and the adapter in one: calling it builds it, as calling a class would.

    It yields one batch per cursor it is given, then runs ``then``.
    """

    def __init__(self, key, cursors=(None,), then=None, build=None):
        self.key, self.service = key, "youtube" if key == C else "spotify"
        self.cursors, self.then, self.build = cursors, then, build
        self.built_from, self.cursors_seen = None, []

    def __call__(self, *values):
        self.built_from = values
        if self.build is not None:
            self.build()
        return self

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
    # pytest keeps one handler for every test, so its formatter has to be put back.
    monkeypatch.setattr(caplog.handler, "formatter", ConstellateFormatter())
    caplog.set_level(logging.INFO, logger="constellate.poll")
    return caplog


def register(monkeypatch, *sources):
    monkeypatch.setattr(poll, "SOURCES", dict.fromkeys(sources, ()))


def last_runs(client):
    return {s["key"]: s["last_run"] for s in client.get("/sources").json()["items"]}


def fails():
    raise ValueError(f"GET /?api_key={SECRET} refused")


def fails_in_its_own_words():
    try:
        fails()
    except ValueError:
        raise RuntimeError("the service refused the request")  # noqa: B904  (the chain is the point)


def fails_as_a_kind_of_runtime_error():
    raise NotImplementedError(f"GET /?api_key={SECRET} refused")


def test_every_source_runs_once_and_the_exit_code_is_zero(monkeypatch, client, log):
    register(monkeypatch, FakeSource(A), FakeSource(C))
    assert poll.main([]) == 0
    shown = {s["key"]: s["recent_runs"] for s in client.get("/sources").json()["items"]}
    assert {k: [r["outcome"] for r in runs] for k, runs in shown.items()} == {A: ["ok"], C: ["ok"]}
    assert f"poll: {A}: ok; new 1" in log.text


def test_only_the_sources_named_run(monkeypatch, client, log):
    register(monkeypatch, FakeSource(A), FakeSource(B), FakeSource(C))
    assert poll.main([C, A]) == 0
    assert set(last_runs(client)) == {A, C}


def test_a_source_another_run_is_at_is_skipped_and_leaves_no_run(monkeypatch, client, log):
    register(monkeypatch, FakeSource(A))
    monkeypatch.setattr(polling, "run_lock", lambda session, key: nullcontext(False))
    assert poll.main([]) == 0
    assert last_runs(client) == {}
    assert f"poll: {A}: skipped, another run of it is going" in log.text


def test_a_name_no_source_has_is_refused_and_not_a_quiet_run(monkeypatch, log):
    register(monkeypatch, FakeSource(A))
    with pytest.raises(SystemExit) as refused:
        poll.main(["lastfm"])
    assert refused.value.code == 2


@pytest.mark.parametrize("unset", [None, SecretStr("")], ids=["missing", "empty"])
def test_a_source_lacking_a_setting_names_it_leaves_no_row_and_is_no_failure(
    monkeypatch, client, log, unset
):
    monkeypatch.setattr(settings, "password_hash", unset)
    lacking = {FakeSource(A): ("owner_id", "password_hash"), FakeSource(C): ()}
    monkeypatch.setattr(poll, "SOURCES", lacking)
    assert poll.main([]) == 0
    assert set(last_runs(client)) == {C}
    assert f"poll: {A}: skipped, not set: CONSTELLATE_PASSWORD_HASH" in log.text


def test_an_adapter_is_built_from_the_settings_it_names_in_their_order(monkeypatch, log):
    source = FakeSource(A)
    monkeypatch.setattr(poll, "SOURCES", {source: ("log_level", "owner_id")})
    assert poll.main([]) == 0
    assert source.built_from == (settings.log_level, OWNER)


@pytest.mark.parametrize(
    "broken", [{"then": fails}, {"build": fails}], ids=["fetching", "building"]
)
def test_a_failing_source_leaves_a_failed_run_and_does_not_stop_the_next(
    monkeypatch, client, log, broken
):
    register(monkeypatch, FakeSource(B, **broken), FakeSource(A))
    assert poll.main([]) == 1
    assert {k: run["outcome"] for k, run in last_runs(client).items()} == {B: "failed", A: "ok"}


def test_a_source_failing_after_its_first_batch_keeps_it_and_the_next_run_gets_its_cursor(
    monkeypatch, session_factory, log
):
    source = FakeSource(A, cursors=({"from": 1},), then=fails)
    register(monkeypatch, source)
    assert (poll.main([]), poll.main([])) == (1, 1)
    assert source.cursors_seen == [None, {"from": 1}]
    with session_factory() as s:
        assert s.scalar(select(func.count()).select_from(Observation)) == 1


@pytest.mark.parametrize(
    "broken",
    [{"then": fails}, {"build": fails}, {"then": fails_in_its_own_words}],
    ids=["fetching", "building", "hidden-context"],
)
def test_a_secret_in_a_failure_reaches_neither_sources_nor_the_log(
    monkeypatch, client, log, broken
):
    register(monkeypatch, FakeSource(A, **broken))
    assert poll.main([]) == 1
    assert SECRET not in client.get("/sources").text + log.text
    assert "in fails" in log.text  # where it failed is still told


@pytest.mark.parametrize(
    ("raised", "shown"),
    [
        (fails_in_its_own_words, "RuntimeError: the service refused the request"),
        (fails, "RuntimeError: ValueError (text withheld)"),
        (fails_as_a_kind_of_runtime_error, "RuntimeError: NotImplementedError (text withheld)"),
    ],
)
def test_only_a_plain_runtime_error_reaches_sources_in_its_own_words(
    monkeypatch, client, log, raised, shown
):
    register(monkeypatch, FakeSource(A, then=raised))
    poll.main([])
    assert last_runs(client)[A]["error"] == shown
