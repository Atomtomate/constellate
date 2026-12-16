"""The timeline."""

import datetime as dt
import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from constellate.api import cursor as page_cursor
from constellate.api.deps import FilterDep, LimitParam, SessionDep
from constellate.api.errors import RESPONSES
from constellate.config import settings
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.services import events

router = APIRouter(tags=["events"], responses=RESPONSES)


class CreatorOut(BaseModel):
    """A creator as credited on one item."""

    id: uuid.UUID
    kind: CreatorKind
    name: str
    role: CreatorRole


class ItemOut(BaseModel):
    """What an event played or watched; the creators are in credit order."""

    id: uuid.UUID
    service: str
    kind: ItemKind
    title: str
    detail: dict[str, str] = Field(description="Labels no total reads, such as an album")
    creators: list[CreatorOut]


class EventOut(BaseModel):
    """One play or watch."""

    id: uuid.UUID
    service: str = Field(description="The event's own service, set even when it names no item")
    started_at: dt.datetime
    local_date: dt.date = Field(description="The day of `started_at` in the response's zone")
    duration_ms: int | None = Field(description="Time played; set only when `measured`")
    duration_basis: DurationBasis
    length_ms: int | None = Field(
        description=(
            "The item's cached length, when one is fresh. Read by basis: an estimate of the time "
            "for `to_end`, an upper bound for `start_only`, unused for `measured`."
        )
    )
    item: ItemOut | None = Field(
        description="Null when no source names the item, as for a removed video"
    )


class EventPage(BaseModel):
    """A page of the timeline."""

    timezone: str = Field(description="The IANA zone `local_date` is in")
    items: list[EventOut]
    next_cursor: str | None = Field(
        description="Pass as `cursor` for the next page; null on the last"
    )


def _out(row) -> EventOut:
    event, item = row.event, row.event.item
    return EventOut(
        id=event.id,
        service=event.service,
        started_at=event.started_at,
        local_date=row.local_date,
        duration_ms=event.duration_ms,
        duration_basis=event.duration_basis,
        length_ms=row.length_ms,
        item=None
        if item is None
        else ItemOut(
            id=item.id,
            service=item.service,
            kind=item.kind,
            title=item.title,
            detail=item.detail,
            creators=[
                CreatorOut(
                    id=link.creator.id,
                    kind=link.creator.kind,
                    name=link.creator.name,
                    role=link.role,
                )
                for link in item.creator_links
            ],
        ),
    )


@router.get("/events")
def list_events(
    session: SessionDep,
    flt: FilterDep,
    item_id: Annotated[uuid.UUID | None, Query(description="Only this item's events")] = None,
    creator_id: Annotated[
        uuid.UUID | None, Query(description="Only events of items this creator is credited on")
    ] = None,
    cursor: Annotated[
        str | None,
        Query(max_length=page_cursor.MAX_CHARS, description="`next_cursor` of the last page"),
    ] = None,
    limit: LimitParam = 50,
) -> EventPage:
    """The timeline, newest first: ordered by `started_at` then `id`, both descending.

    Events change after they are written: a later import can move one, add its item or length,
    or merge it with another, so a page is a reading of the log now.
    """
    after = page_cursor.decode(cursor) if cursor else None
    rows, last = events.timeline(
        session, flt=flt, after=after, limit=limit, item_id=item_id, creator_id=creator_id
    )
    return EventPage(
        timezone=settings.timezone,
        items=[_out(row) for row in rows],
        next_cursor=page_cursor.encode(*last) if last else None,
    )
