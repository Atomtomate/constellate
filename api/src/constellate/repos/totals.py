"""Totals over the log: the four numbers of ``docs/02-domain-model.md`` §1 and the count."""

import datetime as dt
import uuid
from dataclasses import dataclass, replace
from typing import Literal

from sqlalchemy import ColumnElement, Select, case, func, select
from sqlalchemy.orm import Session

from constellate.domain.vocab import DurationBasis
from constellate.models import Creator, Event, Item, ItemCreator
from constellate.repos.catalogue import fresh_length_by_item
from constellate.repos.events import EventFilter
from constellate.repos.local_day import local_day

type Sort = Literal["time", "plays"]


@dataclass(frozen=True)
class Figures:
    """What a set of events adds up to; every field is zero, never null, for an empty set.

    ``unknown_count`` is the events no time can be read for: a ``to_end`` or ``start_only``
    event with no fresh length, and any event with no item.
    """

    measured_ms: int
    estimated_ms: int
    upper_bound_ms: int
    unknown_count: int
    event_count: int


@dataclass(frozen=True)
class DayTotal:
    """One local day's figures."""

    day: dt.date
    figures: Figures


@dataclass(frozen=True)
class SubjectTotal:
    """A creator's or an item's figures, with the id the timeline filters by."""

    id: uuid.UUID
    label: str
    figures: Figures


def _figure_columns(length_ms: ColumnElement[int]) -> list[ColumnElement]:
    """The aggregate columns, spelt once for every grouping; ``length_ms`` may be null.

    A sum over only missing lengths is NULL, made zero here and not in Python: Postgres ranks a
    NULL first, and measured time plus NULL is NULL.
    """

    def total(basis: DurationBasis, ms: ColumnElement[int]) -> ColumnElement[int]:
        return func.coalesce(func.sum(case((Event.duration_basis == basis, ms), else_=0)), 0)

    unknown = case(
        (Event.duration_basis == DurationBasis.MEASURED, 0),
        (length_ms.is_(None), 1),
        else_=0,
    )
    return [
        total(DurationBasis.MEASURED, Event.duration_ms),
        total(DurationBasis.TO_END, length_ms),
        total(DurationBasis.START_ONLY, length_ms),
        func.sum(unknown),
        func.count(Event.id),
    ]


def _figures(values: tuple) -> Figures:
    return Figures(*(int(value) for value in values))


def _base(now: dt.datetime, flt: EventFilter, *columns: ColumnElement) -> Select:
    length = fresh_length_by_item(now)
    return (
        select(*columns, *_figure_columns(length.c.length_ms))
        .select_from(Event)
        .outerjoin(length, length.c.item_id == Event.item_id)
        .where(*flt.conditions())
    )


def totals_by_day(s: Session, *, now: dt.datetime, flt: EventFilter) -> list[DayTotal]:
    """Return the figures of each local day with an event, ascending.

    Weeks and months are the caller's to fold from these, so a bucket cannot cut a day.
    """
    day = local_day(Event.started_at, flt.tz)
    rows = s.execute(_base(now, flt, day).group_by(day).order_by(day))
    return [DayTotal(row[0], _figures(row[1:])) for row in rows]


def _ranked(
    s: Session,
    statement: Select,
    subject_id: ColumnElement,
    label: ColumnElement,
    sort: Sort,
    limit: int,
) -> list[SubjectTotal]:
    measured, estimated, upper, _, plays = list(statement.selected_columns)[2:]
    time = (measured + estimated, upper, plays)
    order = (plays, measured + estimated, upper) if sort == "plays" else time
    statement = statement.group_by(subject_id, label).order_by(
        *(column.desc() for column in order), subject_id
    )
    return [
        SubjectTotal(row[0], row[1], _figures(row[2:])) for row in s.execute(statement.limit(limit))
    ]


def totals_by_creator(
    s: Session, *, now: dt.datetime, flt: EventFilter, sort: Sort, limit: int
) -> list[SubjectTotal]:
    """Return the top ``limit`` creators, each event counted once for each creator credited.

    Rows therefore do not sum to the whole. Credits are reduced to distinct pairs first, so a
    creator holding two roles on one item does not count its events twice.
    """
    credits = select(ItemCreator.item_id, ItemCreator.creator_id).distinct().subquery()
    statement = (
        _base(now, flt, Creator.id, Creator.name)
        .join(credits, credits.c.item_id == Event.item_id)
        .join(Creator, Creator.id == credits.c.creator_id)
    )
    return _ranked(s, statement, Creator.id, Creator.name, sort, limit)


def totals_by_item(
    s: Session, *, now: dt.datetime, flt: EventFilter, sort: Sort, limit: int
) -> list[SubjectTotal]:
    """Return the top ``limit`` items; events with no item are ``count_without_item``'s."""
    statement = _base(now, flt, Item.id, Item.title).join(Item, Item.id == Event.item_id)
    return _ranked(s, statement, Item.id, Item.title, sort, limit)


def count_without_item(s: Session, *, flt: EventFilter) -> int:
    """Count the events with no item in the filter's days and service.

    The kind is ignored: these events have none, and the count says what a by-subject total
    left out.
    """
    conditions = replace(flt, kind=None).conditions()
    return s.scalar(select(func.count(Event.id)).where(Event.item_id.is_(None), *conditions)) or 0
