"""Tests for ``python -m constellate.enrich``, on a YouTube that answers in process."""

import io
import json
import logging
import runpy
import sys
from datetime import UTC, datetime, timedelta
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse

import pytest
from pydantic import SecretStr

from constellate import enrich
from constellate.config import Settings, settings
from constellate.domain.vocab import DurationBasis, ItemKind
from constellate.logging_config import ConstellateFormatter
from constellate.models import CatalogueCache
from constellate.repos import catalogue
from constellate.sources import youtube_data_api
from factories import OWNER, make_event, make_item, make_ref, make_source

DAY = timedelta(days=1)
NOW = datetime.now(UTC)
KEY = "AIza0123456789"


def video(duration):
    return {
        "snippet": {"categoryId": "10", "publishedAt": "2020-01-01T00:00:00Z"},
        "contentDetails": {"duration": duration},
    }


class FakeYoutube:
    """Stands in for ``urlopen``: answers for ``videos``, or raises from request ``fail_at`` on."""

    def __init__(self):
        self.videos, self.requests = {}, []
        self.fail_at, self.error = None, None

    def __call__(self, request, timeout):
        self.requests.append(request)
        if self.fail_at is not None and len(self.requests) >= self.fail_at:
            raise self.error
        known = [{"id": i, **self.videos[i]} for i in self.asked(-1) if i in self.videos]
        return io.BytesIO(json.dumps({"items": known}).encode())

    def asked(self, number):
        query = parse_qs(urlparse(self.requests[number].full_url).query)
        return query["id"][0].split(",")


def refusal(reason, code=403):
    body = json.dumps({"error": {"errors": [{"reason": reason}]}}).encode()
    return HTTPError(f"https://youtube.invalid/?key={KEY}", code, KEY, {}, io.BytesIO(body))


@pytest.fixture
def youtube(monkeypatch, session_factory):
    """The command wired to the test database and to a YouTube that knows no video yet."""
    fake = FakeYoutube()
    monkeypatch.setattr(youtube_data_api, "urlopen", fake)
    monkeypatch.setattr(settings, "owner_id", OWNER)
    monkeypatch.setattr(settings, "youtube_api_key", SecretStr(KEY))
    monkeypatch.setattr(enrich, "SessionLocal", session_factory)
    monkeypatch.setattr(enrich, "configure_logging", lambda: None)
    return fake


@pytest.fixture
def log(monkeypatch, caplog):
    """The log as the installed formatter prints it, tracebacks included."""
    monkeypatch.setattr(caplog.handler, "formatter", ConstellateFormatter())
    caplog.set_level(logging.INFO, logger="constellate.enrich")
    return caplog


def add_video(s, value, *, cached=None, status="found"):
    """A video the log names; ``cached`` is the age of the row a length of one second is in."""
    item = make_item(s, service="youtube", kind=ItemKind.VIDEO)
    ref = make_ref(s, item_id=item.id, namespace="youtube:video", value=value)
    if cached is not None:
        s.add(
            CatalogueCache(
                item_ref_id=ref.id,
                source_id=make_source(s, service="youtube").id,
                fetched_at=NOW - cached,
                status=status,
                length_ms=1000,
            )
        )
    s.commit()
    return ref


def row_of(session_factory, ref):
    with session_factory() as s:
        return s.get(CatalogueCache, ref.id)


def last_run(client):
    (run,) = [s["last_run"] for s in client.get("/sources").json()["items"] if s["last_run"]]
    return run


def test_a_watch_gets_its_videos_length_on_the_timeline(youtube, session, client):
    ref = add_video(session, "abc")
    make_event(
        session,
        service="youtube",
        item_id=ref.item_id,
        duration_ms=None,
        duration_basis=DurationBasis.START_ONLY,
    )
    session.commit()
    youtube.videos["abc"] = video("PT4M13S")
    assert enrich.main() == 0
    (event,) = client.get("/events").json()["items"]
    assert event["length_ms"] == 253_000
    run = last_run(client)
    assert (run["outcome"], run["counts"]["found"], run["error"]) == ("ok", 1, None)


@pytest.mark.parametrize(
    ("duration", "length_ms"),
    [
        ("P1DT2H", 26 * 3_600_000),
        ("P0D", None),  # live or upcoming
        ("P30D", None),  # more milliseconds than the column holds
        ("soon", None),
    ],
)
def test_a_duration_is_the_right_length_or_none(
    youtube, session, session_factory, duration, length_ms
):
    ref = add_video(session, "abc")
    youtube.videos["abc"] = video(duration)
    assert enrich.main() == 0
    row = row_of(session_factory, ref)
    assert (row.status, row.length_ms) == ("found", length_ms)
    assert row.payload == {"category_id": "10", "published_at": "2020-01-01T00:00:00Z"}


def test_a_video_the_answer_leaves_out_is_not_found_and_loses_its_old_length(
    youtube, session, session_factory, client
):
    ref = add_video(session, "gone", cached=26 * DAY)
    assert enrich.main() == 0
    row = row_of(session_factory, ref)
    assert (row.status, row.length_ms, row.payload) == ("not-found", None, None)
    assert last_run(client)["counts"]["not_found"] == 1


def test_new_videos_and_rows_over_25_days_are_due_whatever_the_row_says(session):
    make_ref(session, value="a-track")
    add_video(session, "fresh", cached=25 * DAY)
    old = add_video(session, "old", cached=25 * DAY + timedelta(seconds=1))
    gone = add_video(session, "gone", cached=26 * DAY, status="not-found")
    new = add_video(session, "new")
    due = catalogue.refs_due(session, namespace="youtube:video", now=NOW)
    assert due == {"old": old.id, "gone": gone.id, "new": new.id}


def test_a_failure_partway_keeps_what_was_stored_and_the_next_run_asks_for_the_rest(
    youtube, session, client, log
):
    ids = [f"v{n}" for n in range(51)]
    for value in ids:
        add_video(session, value)
    youtube.videos = dict.fromkeys(ids, video("PT1S"))
    youtube.fail_at, youtube.error = 2, refusal("quotaExceeded")
    assert enrich.main() == 1
    run = last_run(client)
    assert (run["outcome"], run["counts"]["found"]) == ("failed", 50)
    assert run["error"] == "YouTube refused the request: HTTP 403, quotaExceeded"
    youtube.fail_at = None
    assert enrich.main() == 0
    asked = [youtube.asked(number) for number in range(len(youtube.requests))]
    assert asked == [ids[:50], ids[50:], ids[50:]]


@pytest.mark.parametrize(
    "error",
    [refusal(KEY), ValueError(f"Invalid header value {KEY!r}")],
    ids=["quoted-by-youtube", "quoted-by-the-client"],
)
def test_the_key_goes_in_the_header_and_reaches_neither_sources_nor_the_log(
    youtube, session, client, log, error
):
    add_video(session, "abc")
    youtube.fail_at, youtube.error = 1, error
    assert enrich.main() == 1
    assert youtube.requests[0].get_header("X-goog-api-key") == KEY
    assert KEY not in youtube.requests[0].full_url
    assert KEY not in client.get("/sources").text + log.text
    assert "in _videos" in log.text  # where it failed is still told


def test_an_answer_of_another_shape_fails_the_run_and_marks_no_video_gone(
    youtube, monkeypatch, session, session_factory, client
):
    ref = add_video(session, "abc", cached=26 * DAY)
    monkeypatch.setattr(youtube_data_api, "urlopen", lambda *_, **__: io.BytesIO(b"{}"))
    assert enrich.main() == 1
    assert last_run(client)["outcome"] == "failed"
    assert row_of(session_factory, ref).length_ms == 1000


@pytest.mark.parametrize("key", [None, SecretStr(""), SecretStr(KEY)], ids=["none", "empty", "set"])
def test_a_row_over_30_days_is_deleted_with_no_key_and_while_youtube_is_down(
    youtube, monkeypatch, session, session_factory, client, log, key
):
    monkeypatch.setattr(settings, "youtube_api_key", key)
    youtube.fail_at, youtube.error = 1, HTTPError("", 503, "", {}, io.BytesIO(b"<html>"))
    expired = add_video(session, "expired", cached=30 * DAY + timedelta(seconds=1))
    kept = add_video(session, "kept", cached=29 * DAY)
    assert enrich.main() == (1 if key else 0)
    assert row_of(session_factory, expired) is None
    assert row_of(session_factory, kept) is not None
    if key:
        assert "HTTP 503" in log.text
    else:
        assert "skipped, not set: CONSTELLATE_YOUTUBE_API_KEY" in log.text
        assert "youtube-data-api" not in client.get("/sources").text
        assert youtube.requests == []


def test_the_command_run_as_the_scheduler_runs_it_logs_and_exits_zero_without_a_key(
    youtube, monkeypatch, session_factory, log
):
    """Run as ``__main__``, the name under which a logger called ``__name__`` loses its lines."""
    monkeypatch.setattr(settings, "youtube_api_key", None)
    monkeypatch.setattr("constellate.db.SessionLocal", session_factory)
    monkeypatch.setattr("constellate.logging_config.configure_logging", lambda: None)
    monkeypatch.delitem(sys.modules, "constellate.enrich")  # or runpy warns that it is loaded
    with pytest.raises(SystemExit) as exited:
        runpy.run_module("constellate.enrich", run_name="__main__")
    assert (exited.value.code, "skipped, not set" in log.text) == (0, True)


@pytest.mark.parametrize("name", ["youtube_api_key", "spotify_client_id"])
def test_a_real_key_in_the_owners_env_file_does_not_reach_the_suite(tmp_path, name):
    (tmp_path / ".env").write_text(f"CONSTELLATE_{name.upper()}=real")
    assert not getattr(Settings(_env_file=tmp_path / ".env"), name)
