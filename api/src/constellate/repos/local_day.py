"""The local day, in one place: a heading, a bucket and a filter cannot disagree on it."""

import datetime as dt

from sqlalchemy import ColumnElement, Date, String, bindparam, func

#: No zone is further than this from UTC (UTC-12 to UTC+14), so a local day lies wholly within
#: a day of its own UTC date on either side; the coarse bound below rests on it.
_COARSE = dt.timedelta(days=1)


def local_day(column: ColumnElement[dt.datetime], tz: str) -> ColumnElement[dt.date]:
    """The date of an instant column on the wall clock of the IANA zone ``tz``.

    The zone is rendered into the statement as a literal, so a select and its GROUP BY hold the
    same text; Postgres would otherwise read two bound zones as two expressions. SQLite has no
    ``timezone``: the test engine registers one.
    """
    zone = bindparam("zone", tz, type_=String, unique=True, literal_execute=True)
    return func.date(func.timezone(zone, column), type_=Date)


def within_local_days(
    column: ColumnElement[dt.datetime], tz: str, since: dt.date | None, until: dt.date | None
) -> list[ColumnElement[bool]]:
    """Conditions for the local day to lie in [since, until], both ends optional and inclusive.

    The bound on the bare column is looser than the day by construction and only lets its index
    narrow the scan; the comparison on ``local_day`` decides.
    """
    day = local_day(column, tz)
    conditions: list[ColumnElement[bool]] = []
    if since is not None:
        floor = dt.datetime.combine(since, dt.time.min, dt.UTC) - _COARSE
        conditions += [column >= floor, day >= since]
    if until is not None:
        ceiling = dt.datetime.combine(until, dt.time.min, dt.UTC) + 2 * _COARSE
        conditions += [column < ceiling, day <= until]
    return conditions
