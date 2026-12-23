import base64
import datetime as dt
import uuid

import pytest
from pydantic import ValidationError

from constellate.api import cursor
from constellate.config import Settings, settings
from constellate.domain.vocab import DurationBasis, ItemKind
from constellate.models import CacheStatus, RunOutcome
from constellate.repos import catalogue
from factories import (
    T0,
    make_creator,
    make_event,
    make_item,
    make_link,
    make_ref,
    make_run,
    make_source,
)

NOW = dt.datetime.now(dt.UTC)


def seed(session_factory, build):
    """Run ``build(session)`` and commit, returning what it returns."""
    with session_factory() as s:
        result = build(s)
        s.commit()
        return result


def at(day: str, hour: int = 12) -> dt.datetime:
    return dt.datetime.fromisoformat(day).replace(hour=hour, tzinfo=dt.UTC)


def ids(response) -> list[str]:
    return [row["id"] for row in response.json()["items"]]


def test_the_timeline_walks_by_cursor_across_ties_losing_and_repeating_nothing(
    client, session_factory
):
    def build(s):
        ties = [make_event(s, started_at=T0) for _ in range(5)]
        older = make_event(s, started_at=T0 - dt.timedelta(hours=1))
        newer = make_event(s, started_at=T0 + dt.timedelta(hours=1))
        return [newer.id, *sorted((e.id for e in ties), reverse=True), older.id]

    expected = [str(i) for i in seed(session_factory, build)]
    seen, params = [], {"limit": 2}
    while True:
        page = client.get("/events", params=params)
        assert page.status_code == 200
        seen += ids(page)
        if (token := page.json()["next_cursor"]) is None:
            break
        params = {"limit": 2, "cursor": token}
    assert seen == expected
    first = client.get("/events").json()["items"][0]
    assert first["started_at"] == "2026-01-01T13:00:00Z"


def test_an_event_carries_its_item_credits_and_length_and_a_null_item_keeps_its_service(
    client, session_factory
):
    def build(s):
        item = make_item(s, detail={"album": "LP"})
        second, first = make_creator(s, name="B"), make_creator(s, name="A")
        make_link(s, item_id=item.id, creator_id=second.id, position=1)
        make_link(s, item_id=item.id, creator_id=first.id, position=0)
        catalogue.upsert_cache(
            s, item_ref_id=make_ref(s, item_id=item.id).id, source_id=make_source(s).id,
            fetched_at=NOW, status=CacheStatus.FOUND, length_ms=3000, payload=None,
        )  # fmt: skip
        make_event(
            s, item_id=item.id, started_at=T0, duration_ms=None, duration_basis=DurationBasis.TO_END
        )
        make_event(s, service="youtube", started_at=T0 - dt.timedelta(hours=1))
        return item.id, first.id

    item_id, creator_id = seed(session_factory, build)
    body = client.get("/events").json()
    played, bare = body["items"]
    assert body["timezone"] == "UTC"
    assert (played["duration_ms"], played["duration_basis"]) == (None, "to_end")
    assert played["length_ms"] == 3000
    assert played["item"]["id"] == str(item_id)
    assert played["item"]["detail"] == {"album": "LP"}
    assert [(c["name"], c["role"], c["kind"]) for c in played["item"]["creators"]] == [
        ("A", "artist", "artist"),
        ("B", "artist", "artist"),
    ]
    assert (bare["item"], bare["service"], bare["length_ms"]) == (None, "youtube", None)
    assert ids(client.get("/events", params={"service": "youtube"})) == [bare["id"]]
    assert ids(client.get("/events", params={"kind": "track"})) == [played["id"]]
    assert ids(client.get("/events", params={"item_id": str(item_id)})) == [played["id"]]
    assert ids(client.get("/events", params={"creator_id": str(creator_id)})) == [played["id"]]
    assert ids(client.get("/events", params={"creator_id": str(item_id)})) == []


def test_a_local_day_differs_from_the_utc_one_and_heading_and_bucket_agree(
    client, session_factory, monkeypatch
):
    monkeypatch.setattr(settings, "timezone", "Europe/Berlin")
    seed(session_factory, lambda s: make_event(s, started_at=at("2026-01-01", 23)))
    window = {"since": "2026-01-02", "until": "2026-01-02"}
    event = client.get("/events", params=window).json()
    assert event["timezone"] == "Europe/Berlin"
    assert event["items"][0]["local_date"] == "2026-01-02"
    assert event["items"][0]["started_at"] == "2026-01-01T23:00:00Z"
    assert client.get("/events", params={"until": "2026-01-01"}).json()["items"] == []
    periods = client.get("/totals/periods", params=window).json()
    assert periods["timezone"] == "Europe/Berlin"
    assert [(p["period_start"], p["event_count"]) for p in periods["items"]] == [("2026-01-02", 1)]


def test_weeks_start_monday_months_fold_and_a_cut_bucket_counts_only_its_days_inside(
    client, session_factory
):
    days = ["2026-01-03", "2026-01-04", "2026-01-05", "2026-01-31", "2026-02-01", "2026-02-02"]
    seed(session_factory, lambda s: [make_event(s, started_at=at(d)) for d in days])
    wide = {"since": "2025-12-29", "until": "2026-02-08"}

    def starts(**params):
        body = client.get("/totals/periods", params={**wide, **params}).json()
        assert body["bucket"] == params["bucket"]
        return [(p["period_start"], p["event_count"], p["measured_ms"]) for p in body["items"]]

    week = starts(bucket="week")
    assert week == [
        ("2025-12-29", 2, 2000),
        ("2026-01-05", 1, 1000),
        ("2026-01-26", 2, 2000),
        ("2026-02-02", 1, 1000),
    ]
    month = starts(bucket="month")
    assert month == [("2026-01-01", 4, 4000), ("2026-02-01", 2, 2000)]
    assert sum(count for _, count, _ in week) == sum(count for _, count, _ in month) == len(days)
    assert starts(bucket="day")[0] == ("2026-01-03", 1, 1000)
    assert starts(bucket="week", since="2026-01-04") == [
        ("2025-12-29", 1, 1000),
        ("2026-01-05", 1, 1000),
        ("2026-01-26", 2, 2000),
        ("2026-02-02", 1, 1000),
    ]
    assert starts(bucket="month", until="2026-01-31") == [("2026-01-01", 4, 4000)]


def test_periods_default_to_thirty_buckets_back_and_refuse_ranges_out_of_bounds(
    client, session_factory
):
    seed(
        session_factory,
        lambda s: [
            make_event(s, started_at=NOW - dt.timedelta(days=days)) for days in (0, 29, 40, 1200)
        ],
    )

    def counted(**params):
        body = client.get("/totals/periods", params=params).json()
        return sum(p["event_count"] for p in body["items"])

    assert counted() == 2
    assert counted(bucket="week") == counted(bucket="month") == 3
    assert counted(since=(NOW - dt.timedelta(days=45)).date()) == 3

    def refused(path="/totals/periods", **params):
        response = client.get(path, params=params)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "invalid_request"

    refused(since="2026-01-01", until="2025-12-31")
    refused("/events", since="2026-01-02", until="2026-01-01")
    refused("/events", since="1899-12-31")
    refused("/totals/items", until="3000-01-01")
    refused(since="2025-01-01", until="2026-02-05")  # 401 days
    refused(bucket="week", since="2017-01-01", until="2026-01-01")
    refused(bucket="year")
    refused("/events", service="spo\x00tify")
    refused("/events", service="Spotify")
    refused("/events", limit=201)
    ok = client.get("/totals/periods", params={"since": "2025-01-01", "until": "2026-02-04"})
    assert ok.status_code == 200


@pytest.mark.parametrize("basis", [DurationBasis.TO_END, DurationBasis.START_ONLY])
def test_a_play_with_no_known_length_counts_as_unknown_and_ranks_last(
    client, session_factory, basis
):
    """A sum over only missing lengths is NULL: each read answered 500 for such a group."""

    def build(s):
        for title, day, measured in (("Timed", 1, True), ("Lengthless", 2, False)):
            item = make_item(s, title=title)
            make_link(s, item_id=item.id, creator_id=make_creator(s, name=title).id)
            make_event(
                s, item_id=item.id, started_at=at(f"2026-01-0{day}"),
                duration_ms=10 if measured else None,
                duration_basis=DurationBasis.MEASURED if measured else basis,
            )  # fmt: skip

    seed(session_factory, build)
    for path in ("/totals/creators", "/totals/items", "/totals/periods"):
        response = client.get(path, params={"since": "2026-01-01", "until": "2026-01-31"})
        assert response.status_code == 200, path
        timed, lengthless = response.json()["items"]
        assert timed["measured_ms"] == 10
        assert [lengthless[k] for k in ("measured_ms", "estimated_ms", "upper_bound_ms")] == [0] * 3
        assert (lengthless["unknown_count"], lengthless["event_count"]) == (1, 1)


def test_the_rankings_by_time_and_by_plays_and_what_they_omit(client, session_factory):
    def build(s):
        long_item, short_item = make_item(s, title="Long"), make_item(s, title="Short")
        artist = make_creator(s, name="Artist")
        make_link(s, item_id=long_item.id, creator_id=artist.id)
        make_link(s, item_id=short_item.id, creator_id=artist.id)
        make_event(s, item_id=long_item.id, duration_ms=9000, started_at=T0)
        for _ in range(2):
            make_event(s, item_id=short_item.id, duration_ms=1000, started_at=T0)
        make_event(s, started_at=T0)
        make_event(s, service="youtube", started_at=T0)
        make_event(s, started_at=at("2026-03-01"))
        return long_item.id, artist.id

    long_id, artist_id = seed(session_factory, build)
    by_time = client.get("/totals/items").json()
    assert [r["label"] for r in by_time["items"]] == ["Long", "Short"]
    assert by_time["items"][0] == {
        "id": str(long_id), "label": "Long", "measured_ms": 9000, "estimated_ms": 0,
        "upper_bound_ms": 0, "unknown_count": 0, "event_count": 1,
    }  # fmt: skip
    assert by_time["omitted_count"] == 3
    by_plays = client.get("/totals/items", params={"sort": "plays"}).json()
    assert [r["label"] for r in by_plays["items"]] == ["Short", "Long"]
    assert len(client.get("/totals/items", params={"limit": 1}).json()["items"]) == 1
    # A kind and a service narrow the rows; omitted still counts every item-less event there.
    narrowed = client.get(
        "/totals/items", params={"kind": "video", "service": "spotify", "until": "2026-01-31"}
    ).json()
    assert narrowed == {"items": [], "omitted_count": 1}
    kinded = client.get("/totals/creators", params={"kind": ItemKind.TRACK.value}).json()
    [creator] = kinded["items"]
    assert (creator["id"], creator["label"], creator["event_count"]) == (
        str(artist_id), "Artist", 3,
    )  # fmt: skip
    assert kinded["omitted_count"] == 3


ID = "01900000-0000-7000-8000-000000000001"


@pytest.mark.parametrize(
    "text",
    [
        "\xff",
        "{}",
        "[]",
        '["x", "y"]',
        '["2026-01-01T12:00:00+00:00", 7]',
        f'["2026-01-01T12:00:00+00:00","{ID}"]',  # spaced unlike encode's
        f'["2026-01-01T12:00:00", "{ID}"]',  # naive
        f'["1900-01-01T00:00:00", "{ID}"]',  # naive, and before what Windows can convert
        f'["2026-01-01T13:00:00+01:00", "{ID}"]',  # another offset
        f'["0001-01-01T00:00:00+23:59", "{ID}"]',  # before the first instant, in UTC
    ],
)
def test_a_cursor_that_is_not_ours_is_invalid_request(client, text):
    token = base64.urlsafe_b64encode(text.encode("latin-1")).decode().rstrip("=")
    response = client.get("/events", params={"cursor": token})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_a_cursor_round_trips_and_a_long_or_garbled_one_is_refused(client):
    position = (T0, uuid.uuid4())
    assert cursor.decode(cursor.encode(*position)) == position
    for token in ("A" * 500, "!!!"):
        assert client.get("/events", params={"cursor": token}).status_code == 422


def test_sources_never_run_failing_and_running_with_the_dropped_split(client, session_factory):
    def build(s):
        make_source(s, key="a-never", service="youtube")
        failing = make_source(s, key="b-failing")
        make_run(
            s, source_id=failing.id, started_at=T0, finished_at=T0, outcome=RunOutcome.OK,
            counts={"seen": 3},
        )  # fmt: skip
        make_run(
            s, source_id=failing.id, started_at=T0 + dt.timedelta(days=1),
            finished_at=T0 + dt.timedelta(days=1), outcome=RunOutcome.FAILED, error="boom",
            counts={"seen": 5, "dropped": {"podcast": 2}},
        )  # fmt: skip
        make_run(s, source_id=failing.id, started_at=T0 + dt.timedelta(days=2))
        for n in range(12):
            make_run(s, source_id=make_source(s, key=f"c-busy-{n:02}").id, started_at=T0)

    seed(session_factory, build)
    body = client.get("/sources").json()
    assert body["timezone"] == "UTC"
    never, failing, *_ = body["items"]
    assert (never["key"], never["service"]) == ("a-never", "youtube")
    assert (never["last_success_at"], never["last_run"], never["recent_runs"]) == (None, None, [])
    assert failing["last_success_at"] == "2026-01-01T12:00:00Z"
    running, failed, ok = failing["recent_runs"]
    assert failing["last_run"] == running
    assert (running["finished_at"], running["outcome"], running["counts"]) == (None, None, {})
    assert running["dropped"] == {}
    assert (failed["outcome"], failed["error"]) == ("failed", "boom")
    assert (failed["counts"], failed["dropped"]) == ({"seen": 5}, {"podcast": 2})
    assert (ok["counts"], ok["dropped"], ok["error"]) == ({"seen": 3}, {}, None)


def test_a_source_keeps_the_runs_of_a_whole_export(client, session_factory):
    def build(s):
        source = make_source(s)
        for n in range(32):
            make_run(s, source_id=source.id, started_at=T0 + dt.timedelta(minutes=n))

    seed(session_factory, build)
    [source] = client.get("/sources").json()["items"]
    assert len(source["recent_runs"]) == 30


def test_a_mistyped_zone_stops_the_process_at_start():
    assert Settings(timezone="Europe/Berlin").timezone == "Europe/Berlin"
    with pytest.raises(ValidationError):
        Settings(timezone="Europe/Berln")
    with pytest.raises(ValidationError):
        Settings(timezone="../etc")


def test_a_zone_that_names_no_place_stops_the_process_at_start():
    """Postgres reads CET as UTC+1 all year, Python with summer time."""
    assert Settings(timezone="UTC").timezone == "UTC"
    for name in ("CET", "MET", "EET", "WET"):
        with pytest.raises(ValidationError, match="Europe/Berlin"):
            Settings(timezone=name)
