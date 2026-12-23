import datetime as dt

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from constellate.domain.vocab import DurationBasis
from constellate.models import Observation
from constellate.repos import observations
from factories import OWNER, T0, make_event, make_observation, make_ref, make_run, make_source


def test_existing_record_keys_returns_only_the_stored_ones(session):
    make_observation(session, record_key="a")
    make_observation(session, record_key="b")
    assert observations.existing_record_keys(session, ["a", "c", "b", "d"]) == {"a", "b"}


def test_existing_record_keys_of_nothing_is_empty(session):
    assert observations.existing_record_keys(session, []) == set()


def test_existing_record_keys_reads_a_batch_larger_than_one_chunk(session):
    make_observation(session, record_key="k-1499")
    keys = [f"k-{i}" for i in range(1500)]
    assert observations.existing_record_keys(session, keys) == {"k-1499"}


def test_observations_starting_at_takes_the_exact_instant_and_the_named_sources(session):
    source, second = make_source(session, key="asked"), dt.timedelta(seconds=1)
    hit = make_observation(session, source_id=source.id, started_at=T0 + 1200 * second)
    make_observation(session, source_id=source.id, started_at=T0 + 1300 * second)
    make_observation(session, started_at=T0 + 1200 * second)
    instants = [T0 + n * second for n in range(1201)]
    found = observations.observations_starting_at(session, source_keys=["asked"], instants=instants)
    assert [o.id for o in found] == [hit.id]


def test_add_observation_stores_every_field_as_given(session):
    event = make_event(session)
    source = make_source(session)
    run = make_run(session, source_id=source.id)
    ref = make_ref(session)
    stored = observations.add_observation(
        session,
        owner_id=OWNER,
        event_id=event.id,
        source_id=source.id,
        ingest_run_id=run.id,
        record_key="spotify-export:u@t",
        item_ref_id=ref.id,
        started_at=T0,
        ended_at=T0,
        duration_ms=7,
        duration_basis=DurationBasis.MEASURED,
        raw={"ms_played": 7},
    )
    session.expire_all()
    assert (stored.record_key, stored.ended_at, stored.raw, stored.item_ref_id) == (
        "spotify-export:u@t",
        T0,
        {"ms_played": 7},
        ref.id,
    )


def test_add_observation_refuses_a_stored_record_key(session):
    make_observation(session, record_key="dup")
    event, source = make_event(session), make_source(session)
    with pytest.raises(IntegrityError):
        observations.add_observation(
            session,
            owner_id=OWNER,
            event_id=event.id,
            source_id=source.id,
            ingest_run_id=make_run(session, source_id=source.id).id,
            record_key="dup",
            item_ref_id=None,
            started_at=T0,
            ended_at=None,
            duration_ms=None,
            duration_basis=DurationBasis.START_ONLY,
            raw={},
        )


def test_delete_event_observations_takes_only_the_named_sources_of_that_event(session):
    event = make_event(session)
    live, export = make_source(session), make_source(session)
    make_observation(session, event_id=event.id, source_id=live.id)
    kept = make_observation(session, event_id=event.id, source_id=export.id)
    elsewhere = make_observation(session, source_id=live.id)
    kept_id, elsewhere_id = kept.id, elsewhere.id

    removed = observations.delete_event_observations(session, event.id, source_ids=[live.id])
    session.expire_all()
    assert removed == 1
    assert set(session.scalars(select(Observation.id))) == {kept_id, elsewhere_id}


def test_count_observations_in_span_includes_both_bounds_of_the_named_sources_only(session):
    live, other = make_source(session, key="live"), make_source(session, key="other")
    lo, hi = T0, T0 + dt.timedelta(hours=1)
    for source, started_at in [
        (live, lo),
        (live, hi),
        (live, lo - dt.timedelta(seconds=1)),
        (live, hi + dt.timedelta(seconds=1)),
        (other, lo),
    ]:
        make_observation(session, source_id=source.id, started_at=started_at)

    assert observations.count_observations_in_span(session, source_keys=["live"], lo=lo, hi=hi) == 2


def test_source_bytes_counts_only_its_source_and_is_zero_for_none(session):
    mine = make_source(session)
    make_observation(session, source_id=mine.id, record_key="abc", raw={})
    make_observation(session, record_key="other-source", raw={"big": "x" * 100})
    assert observations.source_bytes(session, mine.id) > 3
    assert observations.source_bytes(session, mine.id) < 20
    assert observations.source_bytes(session, make_source(session).id) == 0


def test_source_bytes_counts_bytes_not_characters(session):
    source = make_source(session)
    make_observation(session, source_id=source.id, record_key="é" * 10, raw={})
    assert observations.source_bytes(session, source.id) >= 20


def test_delete_source_observations_says_what_each_was_of_and_spares_other_sources(session):
    mine, ref = make_source(session), make_ref(session)
    named = make_observation(session, source_id=mine.id, item_ref_id=ref.id)
    unnamed = make_observation(session, source_id=mine.id)
    kept = make_observation(session, item_ref_id=ref.id)
    gone = {(named.event_id, ref.item_id), (unnamed.event_id, None)}
    assert set(observations.delete_source_observations(session, mine.id)) == gone
    assert session.scalars(select(Observation.id)).all() == [kept.id]
