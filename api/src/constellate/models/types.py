"""Column types the tables share.

``UtcDateTime`` exists because SQLite drops the offset of a ``timestamptz``: without it, the
hook's SQLite pass would hand back naive values where Postgres hands back aware ones, and the
aware-minus-naive ``TypeError`` would show only under the other engine.
"""

import datetime as dt
from enum import StrEnum

from sqlalchemy import JSON, DateTime, Enum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator


class _AssignedJson(JSON):
    """JSON that is written whenever it is assigned.

    A caller that edits a loaded dict and assigns it back has edited the old value SQLAlchemy
    compares with too, so a comparison would find no change and store nothing.
    """

    def compare_values(self, x: object, y: object) -> bool:
        """Never report an assigned value as unchanged."""
        return False


#: JSON on SQLite, ``jsonb`` on Postgres: one declaration, so a column reads the same on both.
#: ``none_as_null`` makes Python None a SQL NULL and not the JSON value ``null``, so NOT NULL
#: refuses it.
Json = _AssignedJson(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")


class UtcDateTime(TypeDecorator[dt.datetime]):
    """A ``timestamptz`` that binds only aware values and returns aware UTC on every backend."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: dt.datetime | None, dialect: Dialect) -> dt.datetime | None:
        """Refuse a naive instant, and store every other as UTC."""
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("a timestamp must be timezone-aware")
        return value.astimezone(dt.UTC)

    def process_result_value(
        self, value: dt.datetime | None, dialect: Dialect
    ) -> dt.datetime | None:
        """Read back as UTC; SQLite stores the instant without its offset."""
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=dt.UTC)
        return value.astimezone(dt.UTC)


def vocabulary[V: StrEnum](members: type[V], name: str) -> Enum:
    """Return a column type that reads back as a member and is held to the vocabulary by a CHECK.

    ``name`` is the column's, so the constraint is ``ck_<table>_<name>``. A string outside the
    vocabulary is bound as it is, so the database's CHECK refuses it rather than a lookup in
    Python. ``length=None`` keeps the column a plain ``VARCHAR``, the type 0002 spells.
    """
    return Enum(
        members,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=None,
        values_callable=lambda enum: [member.value for member in enum],
    )
