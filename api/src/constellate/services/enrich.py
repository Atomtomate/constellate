"""Fill, refresh and empty the catalogue cache (``docs/02-domain-model.md`` §4).

Nothing here writes the log, which never depends on the cache.
"""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from constellate.models import CacheStatus, RunOutcome
from constellate.repos import catalogue
from constellate.repos import sources as source_repo
from constellate.services.ingest import MAX_ERROR_CHARS, RunSummary, _owned_source
from constellate.services.sources import CatalogueAdapter, shown_error


def delete_expired(session: Session) -> int:
    """Delete every cache row over 30 days old, whichever source it is of, and say how many.

    Apart from ``enrich``, so it happens while the catalogue is down or has no key: the terms bind
    what is stored, not only what is refreshed. Commits.
    """
    deleted = catalogue.delete_expired_cache(session, now=_now())
    session.commit()
    return deleted


def enrich(session: Session, adapter: CatalogueAdapter) -> RunSummary:
    """Ask a catalogue about every ref that is new or due a refresh, and say how the run went.

    Commits itself: the run row first, then each answer as it comes, so a failure keeps what was
    stored and the next run asks only for the rest. A failure is recorded on the run and raised,
    in the words ``SourceAdapter.fetch`` allows.
    """
    source = _owned_source(session, adapter.key, adapter.service)
    due = catalogue.refs_due(session, namespace=adapter.namespace, now=_now())
    run = source_repo.start_run(session, source, owner_id=source.owner_id, started_at=_now())
    session.commit()

    counts = {"found": 0, "not_found": 0, "no_length": 0}
    outcome, error = RunOutcome.OK, None
    try:
        for answers in adapter.lookup(list(due)):
            for value, facts in answers.items():
                catalogue.upsert_cache(
                    session,
                    item_ref_id=due[value],
                    source_id=source.id,
                    fetched_at=_now(),
                    status=CacheStatus.FOUND if facts else CacheStatus.NOT_FOUND,
                    length_ms=facts.length_ms if facts else None,
                    payload=dict(facts.payload) if facts else None,
                )
            session.commit()
            found = [facts for facts in answers.values() if facts]
            counts["found"] += len(found)
            counts["not_found"] += len(answers) - len(found)
            counts["no_length"] += sum(facts.length_ms is None for facts in found)
    except Exception as raised:
        session.rollback()
        outcome, error = RunOutcome.FAILED, shown_error(raised)
    source_repo.finish_run(
        session,
        run,
        finished_at=_now(),
        outcome=outcome,
        counts=counts,
        error=str(error)[:MAX_ERROR_CHARS] if error else None,
    )
    session.commit()
    if error:
        raise error
    return RunSummary(run.id, outcome, counts, False)


def _now() -> datetime:
    return datetime.now(UTC)
