"""The timeline: events newest first, each with its item, its credits and its length."""

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, selectinload

from constellate.models import Event, Item, ItemCreator
from constellate.repos.catalogue import fresh_length_by_item
from constellate.repos.events import EventFilter
from constellate.repos.local_day import local_day


@dataclass(frozen=True)
class TimelineRow:
    """An event with its item and credits loaded, its local date, and its item's length.

    ``length_ms`` is the longest fresh found length of the item, none when no row is fresh or
    the event has no item; which basis reads it is the caller's.
    """

    event: Event
    local_date: dt.date
    length_ms: int | None


def list_timeline(
    s: Session,
    *,
    now: dt.datetime,
    flt: EventFilter,
    after: tuple[dt.datetime, uuid.UUID] | None = None,
    limit: int,
    item_id: uuid.UUID | None = None,
    creator_id: uuid.UUID | None = None,
) -> list[TimelineRow]:
    """Return up to ``limit`` events by ``(started_at, id)`` descending, after a keyset position.

    ``after`` is the last row of the page before: a row is kept only when it sorts strictly
    below it, so ties on ``started_at`` are neither lost nor repeated. An item or creator
    filter drops events with no item. A creator credited twice on an item (two roles) still
    yields the event once, the credit being tested in a subquery and not joined.
    """
    length = fresh_length_by_item(now)
    statement = (
        select(Event, local_day(Event.started_at, flt.tz), length.c.length_ms)
        .outerjoin(length, length.c.item_id == Event.item_id)
        .where(*flt.conditions())
        .options(
            selectinload(Event.item)
            .selectinload(Item.creator_links)
            .selectinload(ItemCreator.creator)
        )
        .order_by(Event.started_at.desc(), Event.id.desc())
        .limit(limit)
    )
    if item_id is not None:
        statement = statement.where(Event.item_id == item_id)
    if creator_id is not None:
        credited = select(ItemCreator.item_id).where(ItemCreator.creator_id == creator_id)
        statement = statement.where(Event.item_id.in_(credited))
    if after is not None:
        started_at, event_id = after
        statement = statement.where(
            or_(
                Event.started_at < started_at,
                and_(Event.started_at == started_at, Event.id < event_id),
            )
        )
    return [TimelineRow(*row) for row in s.execute(statement)]
