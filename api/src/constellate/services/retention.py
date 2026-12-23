"""What leaves the log again, and how much of a live source it may hold.

``docs/02-domain-model.md`` §4 has the rules and their reasons, ADR-0003 what an observation may be
deleted for.
"""

import datetime as dt

from sqlalchemy.orm import Session

from constellate.domain.streams import LIVE_STREAMS, sources_of, stream_of
from constellate.repos import events, items, observations
from constellate.repos import sources as source_repo
from constellate.services.sources import SourceAdapter


def delete_unexported(s: Session, *, service: str, first: dt.datetime, last: dt.datetime) -> int:
    """Delete the plays only live sources saw that started in ``[first, last]``; return how many.

    Call it for the time an export covers, once every record of every file is stored: a play an
    export saw holds no live observation, so one still there is one nothing matched, and a file
    that failed or a record that was rejected may be the very play. A play goes whole, by its own
    start, and its item with it unless something else names that. Commits.
    """
    events.lock_service(s, service)
    seen = events.events_in_span(
        s, service=service, source_keys=sources_of(LIVE_STREAMS), lo=first, hi=last
    )
    gone = [event for event in seen if first <= event.started_at <= last]
    named = {o.item_ref.item_id for e in gone for o in e.observations if o.item_ref is not None}
    for event in gone:
        live = {o.source_id for o in event.observations if stream_of(o.source.key) in LIVE_STREAMS}
        observations.delete_event_observations(s, event.id, source_ids=live)
        events.delete_event_if_empty(s, event.id)
    for item_id in named:
        items.prune_item(s, item_id)
    s.commit()
    return len(gone)


def refuse_over_cap(s: Session, source: type[SourceAdapter]) -> None:
    """Raise a ``RuntimeError`` once the log holds ``max_held_bytes`` of a source that sets one."""
    cap = getattr(source, "max_held_bytes", None)
    stored = source_repo.find_source(s, source.key) if cap is not None else None
    if stored is not None and observations.source_bytes(s, stored.id) >= cap:
        raise RuntimeError(
            f"the log holds {cap // 2**20} MB of it, the most it may; "
            "import a newer export, which replaces it"
        )
