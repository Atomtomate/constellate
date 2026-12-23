"""What every adapter does with a list of records, so an adapter writes only its parser.

A leaf: it imports ``domain/`` and nothing above it, as ``sources/`` modules may.
"""

import json
import logging
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from datetime import UTC, datetime
from typing import Any

from constellate.domain.draft import Batch, DraftEvent

logger = logging.getLogger(__name__)

# Pairing compares every draft with every candidate and the service lock is held per batch.
BATCH_SIZE = 500


class UnknownForm(ValueError):
    """A record of a form its parser does not know; the text is the parser's, never content.

    Raised rather than guessed at: a rejected record keeps its run from ``ok``, so the same file
    is read again once the parser knows the form (``docs/02-domain-model.md`` §2).
    """


def text_of(record: Mapping[str, Any], name: str) -> str | None:
    """Return a field's text, or None when absent, null or blank; anything else is a TypeError."""
    value = record.get(name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"{name} is not text")
    return value if value.strip() else None


def instant_of(record: Mapping[str, Any], name: str) -> datetime:
    """Return a field's ISO 8601 instant in UTC; one without an offset is a ValueError."""
    parsed = datetime.fromisoformat(record.get(name))
    if parsed.utcoffset() is None:
        raise ValueError(f"{name} has no offset")
    return parsed.astimezone(UTC)


def iter_batches(data: bytes, parse: Callable[[object], DraftEvent | str]) -> Iterator[Batch]:
    """Parse a file's JSON array and yield ``batches_of`` its records.

    A file that is not a JSON array fails the run, which is why parsing waits for ``fetch``.
    """
    records = json.loads(data)
    if not isinstance(records, list):
        raise ValueError("the file is not a JSON array")
    yield from batches_of(records, parse)


def batches_of(
    records: Iterable[object], parse: Callable[[object], DraftEvent | str]
) -> Iterator[Batch]:
    """Yield the records' drafts oldest first, in batches of ``BATCH_SIZE``.

    ``parse`` returns a draft, or the reason, as text, that a record is no play and is left out
    on purpose; it raises ``ValueError``, ``TypeError`` or ``OverflowError`` for one that cannot
    be a draft, which is counted as rejected. One warning per cause says how many and where the
    first is; the cause is the exception's type, or an ``UnknownForm``'s text. Both counts ride on
    the first batch, once; no records still yield one batch.
    """
    drafts: list[DraftEvent] = []
    dropped: dict[str, int] = {}
    rejected: Counter[str] = Counter()
    first: dict[str, int] = {}
    for index, record in enumerate(records):
        try:
            parsed = parse(record)
        except (ValueError, TypeError, OverflowError) as error:
            cause = str(error) if isinstance(error, UnknownForm) else type(error).__name__
            rejected[cause] += 1
            first.setdefault(cause, index)
            continue
        if isinstance(parsed, str):
            dropped[parsed] = dropped.get(parsed, 0) + 1
        else:
            drafts.append(parsed)
    for cause, count in rejected.items():
        logger.warning("%d rejected, the first at index %d: %s", count, first[cause], cause)
    refused = rejected.total()
    drafts.sort(key=lambda draft: draft.started_at)
    for start in range(0, max(len(drafts), 1), BATCH_SIZE):
        yield Batch(tuple(drafts[start : start + BATCH_SIZE]), dropped=dropped, rejected=refused)
        dropped, refused = {}, 0
