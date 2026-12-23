"""Sources, their cursors and their runs (``docs/02-domain-model.md`` §1, §2)."""

import datetime as dt
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from constellate.models import IngestRun, RunOutcome, Source


def get_or_create_source(s: Session, *, owner_id: uuid.UUID, key: str, service: str) -> Source:
    """Return the source with this key, creating it on first use.

    Sources are created when first needed rather than seeded, so a source with no adapter
    configured leaves no row. An existing row is returned as it stands: its service is not
    re-checked, since one key has one service for as long as the key exists.
    """
    source = s.scalar(select(Source).where(Source.key == key))
    if source is None:
        source = Source(owner_id=owner_id, key=key, service=service)
        s.add(source)
        s.flush()
    return source


def get_source(s: Session, key: str) -> Source:
    """Return the source with this key; it is an error to ask for one that never ran."""
    return s.scalars(select(Source).where(Source.key == key)).one()


def set_cursor(s: Session, source: Source, cursor: dict[str, Any] | None) -> None:
    """Replace a source's cursor wholesale.

    The caller commits it with the observations it covers, never apart from them
    (``docs/02-domain-model.md`` §2); this never commits on its own.
    """
    source.cursor = cursor
    s.flush()


@contextmanager
def run_lock(s: Session, key: str) -> Iterator[bool]:
    """Hold a source's lock for a whole run; yields False, at once, if another run holds it.

    On a connection of its own, because a run commits many times and a session keeps no connection
    past a commit. A process that dies loses its connection, and the lock with it. Off Postgres
    there is no such lock, and every run is told it holds it.
    """
    engine = s.get_bind()
    if engine.dialect.name != "postgresql":
        yield True
        return
    lock = func.hashtext(f"run:{key}")
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        held = connection.scalar(select(func.pg_try_advisory_lock(lock)))
        try:
            yield held
        finally:
            if held:
                connection.execute(select(func.pg_advisory_unlock(lock)))


def start_run(
    s: Session,
    source: Source,
    *,
    owner_id: uuid.UUID,
    started_at: dt.datetime,
    file_sha256: str | None = None,
) -> IngestRun:
    """Open a run with no outcome. The caller commits it before the first batch is stored.

    Committing it first is what keeps a ``failed`` record from rolling back with the batch
    that failed.
    """
    run = IngestRun(
        owner_id=owner_id, source_id=source.id, started_at=started_at, file_sha256=file_sha256
    )
    s.add(run)
    s.flush()
    return run


def finish_run(
    s: Session,
    run: IngestRun,
    *,
    finished_at: dt.datetime,
    outcome: RunOutcome,
    counts: dict[str, Any],
    error: str | None = None,
) -> None:
    """Close a run with its outcome and what it counted."""
    run.finished_at = finished_at
    run.outcome = outcome
    run.counts = counts
    run.error = error
    s.flush()


def find_ok_run_by_hash(s: Session, source_id: uuid.UUID, file_sha256: str) -> IngestRun | None:
    """Return the latest run of this source that imported this file and ended ok, if any.

    Asked before the file is parsed, so a file offered twice is recognised by its hash. A failed
    or partial run does not count: the same file is read again (``docs/02-domain-model.md`` §1).
    """
    return s.scalar(
        select(IngestRun)
        .where(
            IngestRun.source_id == source_id,
            IngestRun.file_sha256 == file_sha256,
            IngestRun.outcome == RunOutcome.OK,
        )
        .order_by(IngestRun.started_at.desc(), IngestRun.id.desc())
        .limit(1)
    )


@dataclass(frozen=True)
class SourceStatus:
    """A source, its latest runs newest first, and when a run last ended ok.

    ``last_success_at`` may be older than every run in ``recent_runs``: a source failing for a
    week still says when it last worked.
    """

    source: Source
    recent_runs: list[IngestRun]
    last_success_at: dt.datetime | None


def source_statuses(s: Session, *, runs: int) -> list[SourceStatus]:
    """Return every source by key with its latest ``runs`` runs: three queries, however many."""
    rank = (
        func.row_number()
        .over(
            partition_by=IngestRun.source_id,
            order_by=(IngestRun.started_at.desc(), IngestRun.id.desc()),
        )
        .label("rank")
    )
    ranked = select(IngestRun.id.label("id"), rank).subquery()
    latest = s.scalars(
        select(IngestRun)
        .join(ranked, ranked.c.id == IngestRun.id)
        .where(ranked.c.rank <= runs)
        .order_by(IngestRun.started_at.desc(), IngestRun.id.desc())
    )
    by_source: dict[uuid.UUID, list[IngestRun]] = {}
    for run in latest:
        by_source.setdefault(run.source_id, []).append(run)
    succeeded = dict(
        s.execute(
            select(IngestRun.source_id, func.max(IngestRun.finished_at))
            .where(IngestRun.outcome == RunOutcome.OK, IngestRun.finished_at.is_not(None))
            .group_by(IngestRun.source_id)
        ).all()
    )
    return [
        SourceStatus(source, by_source.get(source.id, []), succeeded.get(source.id))
        for source in s.scalars(select(Source).order_by(Source.key))
    ]
