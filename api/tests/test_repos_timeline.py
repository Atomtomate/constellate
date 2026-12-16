import datetime as dt
import uuid

from constellate.domain.vocab import DurationBasis, ItemKind
from constellate.models import CacheStatus
from constellate.repos import catalogue
from constellate.repos.events import EventFilter
from constellate.repos.timeline import list_timeline
from factories import (
    T0,
    make_creator,
    make_event,
    make_item,
    make_link,
    make_ref,
    make_source,
)

NOW = T0 + dt.timedelta(days=1)
FLT = EventFilter(tz="UTC")


def _ids(rows):
    return [row.event.id for row in rows]


def _list(session, flt=FLT, **over):
    return list_timeline(session, now=NOW, flt=flt, limit=50, **over)


def test_newest_first_and_the_keyset_walks_ties_without_loss_or_repeat(session):
    ties = [make_event(session, started_at=T0) for _ in range(5)]
    older = make_event(session, started_at=T0 - dt.timedelta(hours=1))
    newer = make_event(session, started_at=T0 + dt.timedelta(hours=1))
    expected = [newer.id, *sorted((e.id for e in ties), reverse=True), older.id]
    assert _ids(_list(session)) == expected

    seen, after = [], None
    while page := list_timeline(session, now=NOW, flt=FLT, limit=2, after=after):
        seen += _ids(page)
        after = (page[-1].event.started_at, page[-1].event.id)
    assert seen == expected


def test_a_row_carries_item_credits_in_order_local_date_and_length(session):
    item = make_item(session)
    second, first = make_creator(session, name="B"), make_creator(session, name="A")
    make_link(session, item_id=item.id, creator_id=second.id, position=1)
    make_link(session, item_id=item.id, creator_id=first.id, position=0)
    ref, source = make_ref(session, item_id=item.id), make_source(session)
    catalogue.upsert_cache(
        session, item_ref_id=ref.id, source_id=source.id, fetched_at=T0,
        status=CacheStatus.FOUND, length_ms=3000, payload=None,
    )  # fmt: skip
    make_event(session, item_id=item.id, started_at=dt.datetime(2026, 1, 1, 23, 30, tzinfo=dt.UTC))
    [row] = _list(session, EventFilter(tz="Europe/Berlin"))
    assert row.local_date == dt.date(2026, 1, 2)
    assert row.length_ms == 3000
    assert [link.creator.name for link in row.event.item.creator_links] == ["A", "B"]


def test_a_null_item_event_stays_under_service_and_drops_under_the_rest(session):
    item = make_item(session)
    credit = make_link(session, item_id=item.id)
    bare = make_event(session)
    with_item = make_event(session, item_id=item.id)
    assert _ids(_list(session, EventFilter(tz="UTC", service="spotify"))) == sorted(
        [bare.id, with_item.id], reverse=True
    )
    assert _ids(_list(session, EventFilter(tz="UTC", kind=ItemKind.TRACK))) == [with_item.id]
    assert _ids(_list(session, item_id=item.id)) == [with_item.id]
    assert _ids(_list(session, creator_id=credit.creator_id)) == [with_item.id]
    assert _list(session, EventFilter(tz="UTC", kind=ItemKind.VIDEO)) == []


def test_a_creator_credited_twice_on_one_item_yields_each_event_once(session):
    from constellate.domain.vocab import CreatorRole

    item, creator = make_item(session), make_creator(session)
    make_link(session, item_id=item.id, creator_id=creator.id)
    make_link(session, item_id=item.id, creator_id=creator.id, role=CreatorRole.ALBUM_ARTIST)
    event = make_event(session, item_id=item.id)
    assert _ids(_list(session, creator_id=creator.id)) == [event.id]


def test_the_length_is_the_longest_fresh_one_across_refs_and_absent_when_stale(session):
    item, source = make_item(session), make_source(session)
    fresh, stale = make_ref(session, item_id=item.id), make_ref(session, item_id=item.id)
    for ref, fetched, length in [(fresh, NOW, 1000), (stale, NOW - dt.timedelta(days=31), 9000)]:
        catalogue.upsert_cache(
            session, item_ref_id=ref.id, source_id=source.id, fetched_at=fetched,
            status=CacheStatus.FOUND, length_ms=length, payload=None,
        )  # fmt: skip
    make_event(session, item_id=item.id, duration_ms=None, duration_basis=DurationBasis.TO_END)
    assert [row.length_ms for row in _list(session)] == [1000]
    assert (
        list_timeline(session, now=NOW + dt.timedelta(days=40), flt=FLT, limit=5)[0].length_ms
        is None
    )


def test_since_until_and_a_missing_id_filter(session):
    make_event(session, started_at=T0)
    assert _list(session, EventFilter(tz="UTC", since=dt.date(2026, 1, 2))) == []
    assert _list(session, item_id=uuid.uuid4()) == []
