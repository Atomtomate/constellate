import datetime as dt

import pytest
from sqlalchemy import select

from constellate.models import Event
from constellate.repos.local_day import local_day, within_local_days
from factories import make_event

BERLIN = "Europe/Berlin"


def _at(*args):
    return dt.datetime(*args, tzinfo=dt.UTC)


def _day(session, instant, tz):
    event = make_event(session, started_at=instant)
    return session.scalar(select(local_day(Event.started_at, tz)).where(Event.id == event.id))


@pytest.mark.parametrize(
    ("instant", "tz", "expected"),
    [
        (_at(2026, 1, 15, 22, 59), BERLIN, dt.date(2026, 1, 15)),  # winter, UTC+1
        (_at(2026, 1, 15, 23, 0), BERLIN, dt.date(2026, 1, 16)),
        (_at(2026, 7, 15, 21, 59), BERLIN, dt.date(2026, 7, 15)),  # summer, UTC+2
        (_at(2026, 7, 15, 22, 0), BERLIN, dt.date(2026, 7, 16)),
        (_at(2026, 3, 28, 23, 0), BERLIN, dt.date(2026, 3, 29)),  # the night of the change
        (_at(2026, 3, 29, 21, 59), BERLIN, dt.date(2026, 3, 29)),  # now UTC+2
        (_at(2026, 3, 29, 22, 0), BERLIN, dt.date(2026, 3, 30)),
        (_at(2026, 1, 15, 4, 59), "America/New_York", dt.date(2026, 1, 14)),
        (_at(2026, 1, 15, 5, 0), "America/New_York", dt.date(2026, 1, 15)),
    ],
)
def test_the_local_day_turns_over_at_local_midnight(session, instant, tz, expected):
    assert _day(session, instant, tz) == expected


def test_the_filter_keeps_both_end_days_whole(session):
    first = make_event(session, started_at=_at(2026, 1, 14, 23, 0))  # 15th in Berlin
    last = make_event(session, started_at=_at(2026, 1, 16, 22, 59))  # 16th, its last minute
    before = make_event(session, started_at=_at(2026, 1, 14, 22, 59))
    after = make_event(session, started_at=_at(2026, 1, 16, 23, 0))  # the 17th
    found = session.scalars(
        select(Event.id).where(
            *within_local_days(Event.started_at, BERLIN, dt.date(2026, 1, 15), dt.date(2026, 1, 16))
        )
    ).all()
    assert set(found) == {first.id, last.id}
    assert before.id not in found
    assert after.id not in found


def test_an_open_ended_filter_has_no_condition_for_that_end(session):
    assert within_local_days(Event.started_at, BERLIN, None, None) == []
