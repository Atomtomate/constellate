"""Totals: by period, folded from the repo's days, and by creator or item, ranked."""

import datetime as dt
from dataclasses import astuple, replace
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from constellate.repos import totals as repo
from constellate.repos.totals import Figures, SubjectTotal
from constellate.services.errors import Malformed
from constellate.services.events import FIRST_DAY, EventFilter

Bucket = Literal["day", "week", "month"]
Sort = Literal["time", "plays"]

#: The most buckets a period read spans, counting each at its longest.
MAX_BUCKETS = 400
DEFAULT_BUCKETS = 30
_LONGEST_DAYS = {"day": 1, "week": 7, "month": 31}


def _bucket_start(day: dt.date, bucket: Bucket) -> dt.date:
    """The first day of the bucket holding ``day``: itself, its Monday or the 1st of its month."""
    if bucket == "week":
        return day - dt.timedelta(days=day.weekday())
    return day.replace(day=1) if bucket == "month" else day


def _back(start: dt.date, bucket: Bucket, count: int) -> dt.date:
    """The start of the bucket ``count`` buckets before the one starting on ``start``."""
    if bucket == "month":
        year, month = divmod(start.year * 12 + start.month - 1 - count, 12)
        return dt.date(year, month + 1, 1)
    return start - dt.timedelta(days=count * _LONGEST_DAYS[bucket])


def _add(a: Figures, b: Figures) -> Figures:
    return Figures(*(x + y for x, y in zip(astuple(a), astuple(b), strict=True)))


def by_period(s: Session, *, flt: EventFilter, bucket: Bucket) -> list[tuple[dt.date, Figures]]:
    """Return each bucket holding an event as ``(first day, figures)``, ascending.

    The range defaults to today in the zone back to the start of the bucket 30 buckets earlier,
    and may span 400 buckets' worth of days at most. A bucket cut by the range holds only the
    days inside it, but is named by its own first day.
    """
    until = flt.until or dt.datetime.now(ZoneInfo(flt.tz)).date()
    since = flt.since or max(
        FIRST_DAY, _back(_bucket_start(until, bucket), bucket, DEFAULT_BUCKETS)
    )
    if since > until:
        raise Malformed("since is after until")
    if (until - since).days + 1 > MAX_BUCKETS * _LONGEST_DAYS[bucket]:
        raise Malformed(f"A {bucket} read spans at most {MAX_BUCKETS} {bucket}s")
    flt = replace(flt, since=since, until=until)
    folded: dict[dt.date, Figures] = {}
    for day in repo.totals_by_day(s, now=dt.datetime.now(dt.UTC), flt=flt):
        start = _bucket_start(day.day, bucket)
        folded[start] = _add(folded[start], day.figures) if start in folded else day.figures
    return sorted(folded.items())


def by_creator(
    s: Session, *, flt: EventFilter, sort: Sort, limit: int
) -> tuple[list[SubjectTotal], int]:
    """Return the top ``limit`` creators, and how many events had no item to credit."""
    now = dt.datetime.now(dt.UTC)
    rows = repo.totals_by_creator(s, now=now, flt=flt, sort=sort, limit=limit)
    return rows, repo.count_without_item(s, flt=flt)


def by_item(
    s: Session, *, flt: EventFilter, sort: Sort, limit: int
) -> tuple[list[SubjectTotal], int]:
    """Return the top ``limit`` items, and how many events had none."""
    now = dt.datetime.now(dt.UTC)
    rows = repo.totals_by_item(s, now=now, flt=flt, sort=sort, limit=limit)
    return rows, repo.count_without_item(s, flt=flt)
