"""Totals over the log: by period, and the top creators and items."""

import datetime as dt
import uuid
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from constellate.api.deps import FilterDep, LimitParam, SessionDep
from constellate.api.errors import RESPONSES
from constellate.config import settings
from constellate.services import totals
from constellate.services.totals import Bucket, Sort

router = APIRouter(prefix="/totals", tags=["totals"], responses=RESPONSES)


class Figures(BaseModel):
    """What a set of events adds up to, in the four numbers of `docs/02` section 1 and a count."""

    measured_ms: int = Field(description="Time of `measured` events")
    estimated_ms: int = Field(description="Cached lengths of `to_end` events: an estimate")
    upper_bound_ms: int = Field(description="Cached lengths of `start_only` events: a ceiling")
    unknown_count: int = Field(
        description="Events no time can be read for: no fresh length, or no item"
    )
    event_count: int = Field(description="All events counted; the rows of a period read sum to it")


class PeriodTotal(Figures):
    """One bucket of the series."""

    period_start: dt.date = Field(description="The bucket's first day: itself, a Monday or the 1st")


class PeriodTotals(BaseModel):
    """The series, ascending; a period with no event is left out."""

    timezone: str = Field(description="The IANA zone the days are cut in")
    bucket: Bucket
    items: list[PeriodTotal]


class SubjectTotal(Figures):
    """A creator's or an item's figures; `id` filters the timeline."""

    id: uuid.UUID
    label: str = Field(description="The creator's name or the item's title")


class SubjectTotals(BaseModel):
    """The top of a ranking."""

    items: list[SubjectTotal]
    omitted_count: int = Field(
        description=(
            "Events with no item, in the same days and service whatever the `kind`: "
            "no row could hold them"
        )
    )


@router.get("/periods")
def periods(
    session: SessionDep,
    flt: FilterDep,
    bucket: Annotated[Bucket, Query(description="Days, weeks starting Monday, or months")] = "day",
) -> PeriodTotals:
    """Totals per local day, week or month, ascending, with no paging.

    `until` defaults to today in the zone and `since` to the start of the bucket 30 buckets
    before it; a range over 400 buckets' worth of days (a bucket taken as 1, 7 or 31 days) is
    refused. A bucket the range cuts counts only the days inside it. Figures change as lengths
    are cached and events are corrected.
    """
    rows = totals.by_period(session, flt=flt, bucket=bucket)
    return PeriodTotals(
        timezone=settings.timezone,
        bucket=bucket,
        items=[PeriodTotal(period_start=start, **asdict(f)) for start, f in rows],
    )


def _subjects(ranking: tuple[list[totals.SubjectTotal], int]) -> SubjectTotals:
    rows, omitted = ranking
    return SubjectTotals(
        items=[SubjectTotal(id=r.id, label=r.label, **asdict(r.figures)) for r in rows],
        omitted_count=omitted,
    )


_SORT = Annotated[
    Sort,
    Query(
        description=(
            "`time` ranks by measured plus estimated time, then the upper bound, then plays; "
            "`plays` by event count, then those times"
        )
    ),
]


@router.get("/creators")
def creators(
    session: SessionDep,
    flt: FilterDep,
    sort: _SORT = "time",
    limit: LimitParam = 50,
) -> SubjectTotals:
    """The top creators over the days given, all time when none are.

    An event counts once for each creator credited, so rows do not sum to the whole. A ranking,
    not a list: `limit` only, no cursor, since a keyset over a sum shifts as events arrive.
    """
    return _subjects(totals.by_creator(session, flt=flt, sort=sort, limit=limit))


@router.get("/items")
def items(
    session: SessionDep,
    flt: FilterDep,
    sort: _SORT = "time",
    limit: LimitParam = 50,
) -> SubjectTotals:
    """The top items over the days given, all time when none are; ranked like creators."""
    return _subjects(totals.by_item(session, flt=flt, sort=sort, limit=limit))
