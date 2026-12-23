"""Events, and the span read that ``domain/``'s matching is fed from (``docs/02`` §2)."""

import datetime as dt
import uuid
from collections.abc import Collection, Iterator
from dataclasses import dataclass

from sqlalchemy import ColumnElement, Select, delete, exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from constellate.domain.vocab import DurationBasis, ItemKind
from constellate.models import Event, Item, ItemCreator, ItemRef, Observation, Source
from constellate.repos.local_day import within_local_days


@dataclass(frozen=True)
class EventFilter:
    """Which events a read covers: local days in [since, until] in ``tz``, service, item kind.

    An event with no item has no kind, so a ``kind`` filter drops it; the others keep it.
    """

    tz: str
    since: dt.date | None = None
    until: dt.date | None = None
    service: str | None = None
    kind: ItemKind | None = None

    def conditions(self) -> list[ColumnElement[bool]]:
        """The WHERE terms, for the timeline and the totals alike."""
        found = within_local_days(Event.started_at, self.tz, self.since, self.until)
        if self.service is not None:
            found.append(Event.service == self.service)
        if self.kind is not None:
            found.append(Event.item_id.in_(select(Item.id).where(Item.kind == self.kind)))
        return found


def _loaded(statement: Select[tuple[Event]]) -> Select[tuple[Event]]:
    """Make a select give each event every observation, each with its source and what it names.

    A window belongs to a pair of streams and not to an event, and the same-play test reads
    the item's title and credits, so a candidate comes back with all of it. Relationships are
    ``lazy="raise"``: this is the only way to a related row. ``populate_existing``, because a
    read after a delete must not show observations the session still holds from before it.
    """
    return statement.options(
        selectinload(Event.observations).options(
            selectinload(Observation.source),
            selectinload(Observation.item_ref)
            .selectinload(ItemRef.item)
            .selectinload(Item.creator_links)
            .selectinload(ItemCreator.creator),
        )
    ).execution_options(populate_existing=True)


def lock_service(s: Session, service: str) -> None:
    """Take the service's advisory lock until the transaction ends; a no-op off Postgres.

    Two importers matching against one service's events at once could each find no event for
    one play and both create it. SQLite has one writer already.
    """
    if s.get_bind().dialect.name == "postgresql":
        s.execute(select(func.pg_advisory_xact_lock(func.hashtext(service))))


def events_in_span(
    s: Session, *, service: str, source_keys: Collection[str], lo: dt.datetime, hi: dt.datetime
) -> list[Event]:
    """Return a service's events that one of these sources saw start or end within [lo, hi].

    Oldest first by ``(started_at, id)``, with every observation loaded. It narrows by time and
    by source and no further: which of them is the same play is ``domain.matching``'s call, so
    the windows and the name comparison stay tunable outside SQL.
    """
    seen = exists().where(
        Observation.event_id == Event.id,
        Observation.source_id.in_(select(Source.id).where(Source.key.in_(source_keys))),
        or_(
            Observation.started_at.between(lo, hi),
            Observation.ended_at.between(lo, hi),
        ),
    )
    return list(
        s.scalars(
            _loaded(
                select(Event)
                .where(Event.service == service, seen)
                .order_by(Event.started_at, Event.id)
            )
        )
    )


def get_event(s: Session, event_id: uuid.UUID) -> Event | None:
    """Return an event with all its observations loaded, re-read from the database."""
    return s.scalar(_loaded(select(Event).where(Event.id == event_id)))


def events_recorded_by(s: Session, source_keys: Collection[str]) -> Iterator[Event]:
    """Stream every event these sources recorded, oldest first, with their observations only.

    An event none of them recorded is left out, and so is any other source's observation on one
    that is here, so a caller cannot see what it did not ask for. Each event also has its item
    and credits. Read in chunks from one snapshot, in a transaction of its own: an import that
    commits meanwhile is either wholly in or wholly out.
    """
    s.connection(execution_options={"isolation_level": "SERIALIZABLE"})
    from_them = Observation.source_id.in_(select(Source.id).where(Source.key.in_(source_keys)))
    recorded = Event.observations.and_(from_them)
    return iter(
        s.scalars(
            select(Event)
            .where(Event.observations.any(from_them))
            .order_by(Event.started_at, Event.id)
            .options(
                selectinload(recorded).options(
                    selectinload(Observation.source), selectinload(Observation.item_ref)
                ),
                selectinload(Event.item)
                .selectinload(Item.creator_links)
                .selectinload(ItemCreator.creator),
            )
            .execution_options(yield_per=500, populate_existing=True)
        )
    )


def create_event(
    s: Session,
    *,
    owner_id: uuid.UUID,
    service: str,
    item_id: uuid.UUID | None,
    started_at: dt.datetime,
    duration_ms: int | None,
    duration_basis: DurationBasis,
) -> Event:
    """Create an event. Its service and owner are set here and never again."""
    event = Event(
        owner_id=owner_id,
        service=service,
        item_id=item_id,
        started_at=started_at,
        duration_ms=duration_ms,
        duration_basis=duration_basis,
    )
    s.add(event)
    s.flush()
    return event


def set_event_columns(
    s: Session,
    event: Event,
    *,
    item_id: uuid.UUID | None,
    started_at: dt.datetime,
    duration_ms: int | None,
    duration_basis: DurationBasis,
) -> None:
    """Write the four columns precedence resolves; not ``service`` or ``owner_id``."""
    event.item_id = item_id
    event.started_at = started_at
    event.duration_ms = duration_ms
    event.duration_basis = duration_basis
    s.flush()


def delete_event_if_empty(s: Session, event_id: uuid.UUID) -> bool:
    """Delete an event no observation backs; say whether it was deleted.

    An event with no observation has nothing to resolve from, and exists only because the
    re-sourcing delete took its last one.
    """
    has_observation = exists().where(Observation.event_id == event_id)
    deleted = s.execute(delete(Event).where(Event.id == event_id, ~has_observation)).rowcount
    return deleted > 0
