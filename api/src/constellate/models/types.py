"""Column types and the CHECK-list helper the tables share.

``UtcDateTime`` exists because SQLite drops the offset of a ``timestamptz``: without it, the
hook's SQLite pass would hand back naive values where Postgres hands back aware ones, and the
aware-minus-naive ``TypeError`` would show only under the other engine.
"""

import datetime as dt
from enum import StrEnum

from sqlalchemy import JSON, DateTime, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

#: JSON on SQLite, ``jsonb`` on Postgres: one declaration, so a column reads the same on both.
#: ``none_as_null`` makes Python None a SQL NULL and not the JSON value ``null``, so NOT NULL
#: refuses it.
Json = JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")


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


class Vocabulary[V: StrEnum](TypeDecorator[V]):
    """A ``String`` column that reads back as a member of its vocabulary.

    The domain's rules compare members by identity, which a plain ``str`` from a loaded row
    would fail. Binding passes a string through unchanged, so one outside the vocabulary
    still reaches the database and the ``in_list`` CHECK is what refuses it.
    """

    impl = String
    cache_ok = True

    def __init__(self, members: type[V]) -> None:
        """Bind the type to the vocabulary it reads back as."""
        super().__init__()
        self.members = members

    def process_bind_param(self, value: V | str | None, dialect: Dialect) -> str | None:
        """Pass the value on as a plain string, leaving the CHECK to judge it."""
        return None if value is None else str(value)

    def process_result_value(self, value: str | None, dialect: Dialect) -> V | None:
        """Return the vocabulary's member for the stored string."""
        return None if value is None else self.members(value)


def in_list(column: str, members: type[StrEnum]) -> str:
    """Return a ``CHECK`` expression holding ``column`` to the members of a vocabulary.

    Built from the enum, never retyped, so the database's list and the domain's cannot drift
    apart; ``tests/test_models.py`` pushes every member through to prove it.
    """
    values = ", ".join(f"'{member.value}'" for member in members)
    return f"{column} IN ({values})"
