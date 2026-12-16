import datetime as dt

import pytest

from constellate.domain.vocab import CreatorRole, DurationBasis, ItemKind
from constellate.models import CacheStatus
from constellate.repos import catalogue
from constellate.repos.events import EventFilter
from constellate.repos.totals import (
    Figures,
    count_without_item,
    totals_by_creator,
    totals_by_day,
    totals_by_item,
)
from factories import T0, make_creator, make_event, make_item, make_link, make_ref, make_source

NOW = T0 + dt.timedelta(days=1)
FLT = EventFilter(tz="UTC")
M, E, U = DurationBasis.MEASURED, DurationBasis.TO_END, DurationBasis.START_ONLY


def _play(session, item, basis=M, ms=None, at=T0):
    ms = (1000 if basis == M else None) if ms is None else ms
    return make_event(
        session, item_id=item.id if item else None, duration_basis=basis, duration_ms=ms,
        started_at=at, service=item.service if item else "spotify",
    )  # fmt: skip


def _length(session, item, length, fetched_at=NOW, source=None):
    catalogue.upsert_cache(
        session, item_ref_id=make_ref(session, item_id=item.id).id,
        source_id=(source or make_source(session)).id, fetched_at=fetched_at,
        status=CacheStatus.FOUND, length_ms=length, payload=None,
    )  # fmt: skip


def _by_day(session, **over):
    return totals_by_day(session, now=NOW, flt=EventFilter(tz="UTC", **over))


def test_each_basis_with_a_fresh_a_stale_and_a_missing_length(session):
    fresh, stale, missing = make_item(session), make_item(session), make_item(session)
    _length(session, fresh, 5000)
    _length(session, stale, 7000, fetched_at=NOW - dt.timedelta(days=31))
    for item in (fresh, stale, missing):
        _play(session, item, E)
        _play(session, item, U)
    _play(session, fresh, M, 300)
    _play(session, None, M, 40)
    _play(session, None, E)  # no item: unknown
    [day] = _by_day(session)
    assert day.figures == Figures(
        measured_ms=340, estimated_ms=5000, upper_bound_ms=5000, unknown_count=5, event_count=9
    )


def test_days_are_local_ascending_and_only_those_with_events(session):
    item = make_item(session)
    _play(session, item, at=dt.datetime(2026, 1, 3, 23, 30, tzinfo=dt.UTC))
    _play(session, item, at=dt.datetime(2026, 1, 1, 10, 0, tzinfo=dt.UTC))
    _play(session, item, at=dt.datetime(2026, 1, 3, 10, 0, tzinfo=dt.UTC))
    rows = totals_by_day(session, now=NOW, flt=EventFilter(tz="Europe/Berlin"))
    assert [(r.day, r.figures.event_count) for r in rows] == [
        (dt.date(2026, 1, 1), 1),
        (dt.date(2026, 1, 3), 1),
        (dt.date(2026, 1, 4), 1),
    ]


def test_an_empty_range_has_no_rows_and_a_zero_omitted_count(session):
    assert _by_day(session) == []
    assert count_without_item(session, flt=FLT) == 0


def test_two_roles_on_one_item_count_each_event_once(session):
    item, creator = make_item(session), make_creator(session, name="Duo")
    make_link(session, item_id=item.id, creator_id=creator.id)
    make_link(session, item_id=item.id, creator_id=creator.id, role=CreatorRole.ALBUM_ARTIST)
    _play(session, item)
    [row] = totals_by_creator(session, now=NOW, flt=FLT, sort="time", limit=10)
    assert (row.id, row.label, row.figures.event_count) == (creator.id, "Duo", 1)


@pytest.mark.parametrize("sort", ["time", "plays"])
def test_both_sorts_break_ties_by_the_next_key_and_the_id(session, sort):
    # A: 2 plays, 1000 ms. B: 1 play, 2000 ms. C and D: 1 play, 500 ms, so the id decides.
    ids = {}
    for title, plays in {"A": [500, 500], "B": [2000], "C": [500], "D": [500]}.items():
        item = make_item(session, title=title)
        ids[title] = item.id
        for ms in plays:
            _play(session, item, M, ms)
    rows = totals_by_item(session, now=NOW, flt=FLT, sort=sort, limit=10)
    tied = sorted("CD", key=ids.get)
    # time puts B (2000) above A (1000); plays puts A (2 plays) above B, the time order next.
    assert [r.label for r in rows] == (["B", "A"] if sort == "time" else ["A", "B"]) + tied


def test_creator_totals_sum_time_and_the_upper_bound_ranks_before_the_count(session):
    big, small = make_creator(session, name="big"), make_creator(session, name="small")
    long_item, short_item = make_item(session), make_item(session)
    make_link(session, item_id=long_item.id, creator_id=big.id)
    make_link(session, item_id=short_item.id, creator_id=small.id)
    _length(session, long_item, 9000)
    _length(session, short_item, 100)
    _play(session, long_item, U)
    _play(session, short_item, U)
    _play(session, short_item, U)
    rows = totals_by_creator(session, now=NOW, flt=FLT, sort="time", limit=10)
    assert [r.label for r in rows] == ["big", "small"]
    assert rows[0].figures.upper_bound_ms == 9000
    assert rows[1].figures.upper_bound_ms == 200
    assert totals_by_creator(session, now=NOW, flt=FLT, sort="time", limit=1)[0].label == "big"


def test_kind_and_service_filter_and_the_omitted_count_ignores_kind(session):
    track, video = make_item(session), make_item(session, service="youtube", kind=ItemKind.VIDEO)
    _play(session, track)
    _play(session, video)
    make_event(session, service="youtube")
    make_event(session, service="spotify")
    assert [r.figures.event_count for r in _by_day(session, kind=ItemKind.VIDEO)] == [1]
    assert [r.figures.event_count for r in _by_day(session, service="youtube")] == [2]
    youtube = EventFilter(tz="UTC", service="youtube", kind=ItemKind.VIDEO)
    assert count_without_item(session, flt=youtube) == 1
    assert count_without_item(session, flt=FLT) == 2
