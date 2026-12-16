import datetime as dt

from constellate.domain.vocab import CreatorRole, DurationBasis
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


def test_a_creator_credited_twice_on_one_item_yields_each_event_once(session):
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
