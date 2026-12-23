import datetime as dt

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from constellate.models import IngestRun, RunOutcome, Source
from constellate.repos import sources
from factories import OWNER, T0, make_observation, make_run, make_source


def test_get_or_create_source_creates_once_and_stamps_the_owner(session):
    first = sources.get_or_create_source(session, owner_id=OWNER, key="lastfm", service="spotify")
    second = sources.get_or_create_source(session, owner_id=OWNER, key="lastfm", service="spotify")
    assert first.id == second.id
    assert first.owner_id == OWNER
    assert first.cursor is None


def test_set_cursor_replaces_it_wholesale(session):
    source = make_source(session)
    sources.set_cursor(session, source, {"from": 1})
    sources.set_cursor(session, source, {"until": 2})
    session.expire_all()
    assert source.cursor == {"until": 2}


def test_set_cursor_stores_a_nested_edit_of_the_loaded_cursor(session):
    source = make_source(session, cursor={"open": {"ms": 30000}})
    session.expire_all()
    cursor = dict(source.cursor)
    cursor["open"]["ms"] = 60000
    sources.set_cursor(session, source, cursor)
    session.expire_all()
    assert source.cursor == {"open": {"ms": 60000}}


def test_start_run_opens_a_run_with_no_outcome(session):
    source = make_source(session)
    run = sources.start_run(session, source, owner_id=OWNER, started_at=T0, file_sha256="ab")
    assert (run.source_id, run.owner_id, run.outcome, run.file_sha256) == (
        source.id,
        OWNER,
        None,
        "ab",
    )


def test_finish_run_records_outcome_counts_and_error(session):
    run = make_run(session)
    end = T0 + dt.timedelta(minutes=1)
    sources.finish_run(
        session, run, finished_at=end, outcome=RunOutcome.FAILED, counts={"new": 3}, error="boom"
    )
    session.expire_all()
    assert (run.finished_at, run.outcome, run.counts, run.error) == (
        end,
        "failed",
        {"new": 3},
        "boom",
    )


def test_find_ok_run_by_hash_ignores_a_partial_run(session):
    run = make_run(session, file_sha256="ab", outcome=RunOutcome.PARTIAL)
    assert sources.find_ok_run_by_hash(session, run.source_id, "ab") is None


def test_find_ok_run_by_hash_ignores_failed_runs_and_other_files(session):
    source = make_source(session)
    make_run(session, source_id=source.id, file_sha256="ab", outcome="failed")
    make_run(session, source_id=source.id, file_sha256="cd", outcome="ok")
    assert sources.find_ok_run_by_hash(session, source.id, "ab") is None
    ok = make_run(session, source_id=source.id, file_sha256="ab", outcome="ok")
    assert sources.find_ok_run_by_hash(session, source.id, "ab").id == ok.id


def test_find_ok_run_by_hash_is_per_source(session):
    run = make_run(session, file_sha256="ab", outcome="ok")
    assert sources.find_ok_run_by_hash(session, make_source(session).id, "ab") is None
    assert sources.find_ok_run_by_hash(session, run.source_id, "ab").id == run.id


def test_source_statuses_give_recent_runs_newest_first_and_a_last_success_beyond_them(session):
    busy, idle = make_source(session, key="busy"), make_source(session, key="idle")
    hour = dt.timedelta(hours=1)
    make_run(
        session, source_id=busy.id, started_at=T0, finished_at=T0 + hour, outcome=RunOutcome.OK
    )
    for n in (1, 2, 3):
        make_run(
            session, source_id=busy.id, started_at=T0 + n * hour, outcome=RunOutcome.FAILED,
            finished_at=T0 + n * hour,
        )  # fmt: skip
    make_run(session, source_id=idle.id, started_at=T0)
    with_runs, without = sources.source_statuses(session, runs=2)
    assert [r.started_at for r in with_runs.recent_runs] == [T0 + 3 * hour, T0 + 2 * hour]
    assert with_runs.last_success_at == T0 + hour
    assert (with_runs.source.key, without.source.key) == ("busy", "idle")
    assert without.last_success_at is None
    assert len(without.recent_runs) == 1


def test_find_source_is_none_for_an_unknown_key(session):
    make_source(session, key="known")
    assert sources.find_source(session, "known").key == "known"
    assert sources.find_source(session, "unknown") is None


def test_delete_source_takes_its_runs_with_it(session):
    source = make_source(session)
    make_run(session, source_id=source.id)
    other = make_run(session)
    sources.delete_source(session, source)
    assert session.scalars(select(IngestRun.id)).all() == [other.id]
    assert session.get(Source, source.id) is None


def test_delete_source_is_refused_while_an_observation_is_left(session):
    source = make_source(session)
    make_observation(session, source_id=source.id)
    with pytest.raises(IntegrityError):
        sources.delete_source(session, source)
