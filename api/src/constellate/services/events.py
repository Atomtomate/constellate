"""The timeline, and the filter every read of the log shares."""

import datetime as dt
import uuid

from sqlalchemy.orm import Session

from constellate.config import settings
from constellate.domain.vocab import ItemKind
from constellate.repos.events import EventFilter
from constellate.repos.timeline import TimelineRow, list_timeline
from constellate.services.errors import Malformed

#: Dates are bounded because the queries widen a bound by a day or two, which would overflow
#: ``date`` at its ends and leave a 500 for a user's mistake.
FIRST_DAY = dt.date(1900, 1, 1)
LAST_DAY = dt.date(2999, 12, 31)


def event_filter(
    *,
    since: dt.date | None,
    until: dt.date | None,
    service: str | None,
    kind: ItemKind | None,
) -> EventFilter:
    """Build the filter, in the configured zone; refuse dates out of bounds or out of order."""
    for day in (since, until):
        if day is not None and not FIRST_DAY <= day <= LAST_DAY:
            raise Malformed(f"Dates run from {FIRST_DAY} to {LAST_DAY}")
    if since is not None and until is not None and since > until:
        raise Malformed("since is after until")
    return EventFilter(tz=settings.timezone, since=since, until=until, service=service, kind=kind)


def timeline(
    s: Session,
    *,
    flt: EventFilter,
    after: tuple[dt.datetime, uuid.UUID] | None,
    limit: int,
    item_id: uuid.UUID | None,
    creator_id: uuid.UUID | None,
) -> tuple[list[TimelineRow], tuple[dt.datetime, uuid.UUID] | None]:
    """Return a page of the timeline and the position after it, none on the last page."""
    rows = list_timeline(
        s,
        now=dt.datetime.now(dt.UTC),
        flt=flt,
        after=after,
        limit=limit + 1,
        item_id=item_id,
        creator_id=creator_id,
    )
    page = rows[:limit]
    last = page[-1].event if len(rows) > limit else None
    return page, (last.started_at, last.id) if last else None
