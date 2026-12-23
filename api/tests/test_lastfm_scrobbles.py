"""The Last.fm adapter, alone and as the poll runs it, on invented answers and no network."""

import io
import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlsplit

import pytest
from pydantic import SecretStr

from constellate import poll
from constellate.config import settings
from constellate.domain.draft import Ref
from constellate.domain.vocab import CreatorRole, DurationBasis, ItemKind
from constellate.repos.observations import source_bytes
from constellate.repos.sources import get_source
from constellate.sources import lastfm_scrobbles, records
from constellate.sources.lastfm_scrobbles import LastfmScrobbles, parse_scrobble
from factories import OWNER

FIXTURES = Path(__file__).parent / "fixtures" / "lastfm_scrobbles"
KEY = "0123456789abcdef0123456789abcdef"
URL = f"https://ws.example/2.0/?api_key={KEY}"


def read(name) -> bytes:
    return (FIXTURES / f"{name}.json").read_bytes()


def page(tracks, pages=1) -> bytes:
    """One answer in the live service's shape, holding ``tracks`` as given."""
    answer = {"track": tracks, "@attr": {"page": "1", "totalPages": str(pages)}}
    return json.dumps({"recenttracks": answer}).encode()


_PLAYING_NOW, SONG_A, SONG_C, SONG_B = json.loads(read("page-1"))["recenttracks"]["track"]
NEWEST = 1797761600  # when Song A started


class FakeLastfm:
    """Stands in for ``urlopen``: returns the page asked for, or raises it, and keeps the query."""

    def __init__(self, *pages):
        self.pages, self.asked = pages, []

    def __call__(self, request, timeout):
        self.asked.append(dict(parse_qsl(urlsplit(request.full_url).query)))
        answer = self.pages[int(self.asked[-1]["page"]) - 1]
        if isinstance(answer, Exception):
            raise answer
        response = io.BytesIO(answer)
        response.status = 200
        return response


@pytest.fixture
def lastfm(monkeypatch):
    """Make Last.fm answer with these pages; returns the fake, which knows what it was asked."""

    def answer(*pages):
        fake = FakeLastfm(*pages)
        monkeypatch.setattr(lastfm_scrobbles, "urlopen", fake)
        return fake

    return answer


def fetched(cursor=None):
    return list(LastfmScrobbles("invented-listener", SecretStr(KEY)).fetch(cursor))


def test_a_scrobble_is_a_play_to_the_end_known_by_its_names_and_its_start():
    draft = parse_scrobble(SONG_A)
    assert draft.record_key == f"lastfm:invented band|song a@{NEWEST}"
    assert draft.item_ref == Ref("lastfm:track", "invented band|song a")
    assert draft.started_at == datetime(2026, 12, 20, 10, 13, 20, tzinfo=UTC)
    assert (draft.duration_ms, draft.duration_basis) == (None, DurationBasis.TO_END)
    hint = draft.item_hint
    assert (hint.kind, hint.title, hint.detail) == (
        ItemKind.TRACK,
        "Song A",
        {"album": "Invented Album"},
    )
    (artist,) = hint.creators
    assert (artist.name, artist.role) == ("Invented Band", CreatorRole.ARTIST)
    assert artist.ref == Ref("spotify:artist-name", "invented band")


def test_the_record_is_kept_whole_but_for_its_images():
    assert "image" in SONG_A
    assert parse_scrobble(SONG_A).raw == {k: v for k, v in SONG_A.items() if k != "image"}


def test_a_blank_album_is_no_album():
    assert parse_scrobble(SONG_C).item_hint.detail == {}


def test_the_documented_shape_reads_as_the_live_one_does(lastfm):
    lastfm(read("documented"))
    ((draft,),) = [batch.drafts for batch in fetched()]
    live = parse_scrobble(SONG_A)
    assert (draft.record_key, draft.item_hint) == (live.record_key, live.item_hint)


def test_every_page_is_read_the_oldest_play_first_and_the_one_playing_now_left_out(lastfm):
    service = lastfm(read("page-1"), read("page-2"))
    (batch,) = fetched()
    titles = [draft.item_hint.title for draft in batch.drafts]
    assert titles == ["Song A", "Song B", "Song B", "Song C", "Song A"]
    assert batch.rejected == 0
    first, second = service.asked
    assert (first.pop("page"), second.pop("page")) == ("1", "2")
    assert first == second
    asked = (first["user"], first["api_key"], first["limit"])
    assert asked == ("invented-listener", KEY, "200")


def test_a_page_of_one_scrobble_holds_it_without_a_list(lastfm):
    lastfm(page(SONG_A))
    (batch,) = fetched()
    assert [draft.item_hint.title for draft in batch.drafts] == ["Song A"]


def test_the_first_poll_looks_back_thirty_days_and_a_later_one_a_day_before_the_cursor(lastfm):
    service = lastfm(page([], pages=0))
    fetched()
    fetched({"uts": NEWEST})
    first, later = (int(query["from"]) for query in service.asked)
    month_ago = datetime.now(UTC) - timedelta(days=30)
    assert abs(first - month_ago.timestamp()) < 60
    assert later == NEWEST - 86_400


@pytest.mark.parametrize("cursor", [None, {"uts": NEWEST}])
def test_an_answer_with_no_scrobble_leaves_the_cursor_as_it_was(lastfm, cursor):
    lastfm(page([], pages=0))
    (batch,) = fetched(cursor)
    assert (batch.drafts, batch.cursor) == ((), cursor)


def test_a_play_that_arrives_late_does_not_move_the_cursor_back(lastfm):
    lastfm(page([SONG_B]))
    (batch,) = fetched({"uts": NEWEST})
    assert (len(batch.drafts), batch.cursor) == (1, {"uts": NEWEST})


def test_each_batch_carries_the_time_of_its_own_newest_scrobble(lastfm, monkeypatch):
    monkeypatch.setattr(records, "BATCH_SIZE", 2)
    lastfm(read("page-1"), read("page-2"))
    assert [batch.cursor["uts"] for batch in fetched()] == [NEWEST - 600, NEWEST - 300, NEWEST]


@pytest.mark.parametrize(
    "row",
    [
        "a text",
        SONG_A | {"date": None},
        SONG_A | {"date": "20 Dec 2026"},
        SONG_A | {"date": {"uts": "soon"}},
        SONG_A | {"date": {"uts": "9" * 15}},
        SONG_A | {"artist": {"#text": ""}},
        SONG_A | {"name": 7},
    ],
    ids=["no object", "no date", "date as text", "no number", "too far", "no artist", "no title"],
)
def test_a_row_that_is_no_scrobble_is_counted_and_spares_the_others(lastfm, row):
    lastfm(page([row, SONG_B]))
    (batch,) = fetched()
    assert (batch.rejected, len(batch.drafts)) == (1, 1)


@pytest.fixture
def polled(monkeypatch, session_factory, client, caplog):
    """Run the source as the scheduler does, on the test database; returns its run as shown."""
    monkeypatch.setattr(settings, "owner_id", OWNER)
    monkeypatch.setattr(settings, "lastfm_user", "invented-listener")
    monkeypatch.setattr(settings, "lastfm_api_key", SecretStr(KEY))
    monkeypatch.setattr(poll, "SessionLocal", session_factory)
    monkeypatch.setattr(poll, "configure_logging", lambda: None)
    caplog.set_level(logging.INFO, logger="constellate.poll")

    def run():
        poll.main(["lastfm-scrobbles"])
        (source,) = client.get("/sources").json()["items"]
        return source["last_run"]

    return run


def test_a_play_is_stored_once_however_often_a_poll_sees_it(lastfm, polled, client):
    lastfm(read("page-1"), read("page-2"))
    first, again = polled()["counts"], polled()["counts"]
    assert (first["new"], first["repeated"]) == (4, 1)
    assert (again["new"], again["duplicate"], again["repeated"]) == (0, 4, 1)
    shown = client.get("/events").json()["items"]
    assert [event["item"]["title"] for event in shown] == ["Song A", "Song C", "Song B", "Song A"]


def http_error(status, body):
    return HTTPError(URL, status, "refused", {}, io.BytesIO(body))


@pytest.mark.parametrize(
    ("answer", "said"),
    [
        (lambda: http_error(403, read("error-invalid-key")), "refused: the API key is not valid"),
        (lambda: http_error(429, read("error-rate-limit")), "refused: too many requests"),
        (lambda: http_error(500, b'{"message": "failed", "error": 8}'), "refused: error 8"),
        (lambda: read("error-invalid-key"), "refused: the API key is not valid"),
        (lambda: http_error(402, b"<html>"), "gave no JSON, with HTTP status 402"),
        (lambda: URLError(URL), "was not reached: URLError"),
    ],
    ids=["a bad key", "too often", "another code", "with status 200", "no JSON", "no network"],
)
def test_a_failed_poll_says_why_and_shows_the_key_nowhere(lastfm, polled, caplog, answer, said):
    lastfm(answer())
    run = polled()
    assert (run["outcome"], run["error"]) == ("failed", f"RuntimeError: Last.fm {said}")
    assert KEY not in json.dumps(run) + caplog.text


@pytest.mark.parametrize(("spare_bytes", "outcome"), [(1, "ok"), (0, "failed")])
def test_last_fm_is_asked_for_more_only_while_the_log_may_hold_more(
    lastfm, polled, session_factory, monkeypatch, spare_bytes, outcome
):
    service = lastfm(page([SONG_A]))
    polled()
    with session_factory() as s:
        held = source_bytes(s, get_source(s, "lastfm-scrobbles").id)
    monkeypatch.setattr(LastfmScrobbles, "max_held_bytes", held + spare_bytes)
    assert polled()["outcome"] == outcome
    assert len(service.asked) == (2 if outcome == "ok" else 1)
