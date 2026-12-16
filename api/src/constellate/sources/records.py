"""What every file adapter does with a JSON array of records, so an adapter writes only its parser.

A leaf: it imports ``domain/`` and nothing above it, as ``sources/`` modules may.
"""

import json
import logging
from collections.abc import Callable, Iterator

from constellate.domain.draft import Batch, DraftEvent

logger = logging.getLogger(__name__)

# Pairing compares every draft with every candidate and the service lock is held per batch.
BATCH_SIZE = 500


def iter_batches(data: bytes, parse: Callable[[object], DraftEvent | str]) -> Iterator[Batch]:
    """Parse a JSON array and yield its drafts oldest first, in batches of ``BATCH_SIZE``.

    ``parse`` returns a draft, or the reason, as text, that a record is no play and is left out
    on purpose; it raises ``ValueError``, ``TypeError`` or ``OverflowError`` for one that cannot
    be a draft, which is counted as rejected with one warning of its index and the exception's
    type, never its text. Both counts ride on the first batch, once; a file with no records still
    yields one batch. A file that is not a JSON array fails the run.
    """
    records = json.loads(data)
    if not isinstance(records, list):
        raise ValueError("the file is not a JSON array")
    drafts: list[DraftEvent] = []
    dropped: dict[str, int] = {}
    rejected = 0
    for index, record in enumerate(records):
        try:
            parsed = parse(record)
        except (ValueError, TypeError, OverflowError) as error:
            rejected += 1
            logger.warning("record %d rejected: %s", index, type(error).__name__)
            continue
        if isinstance(parsed, str):
            dropped[parsed] = dropped.get(parsed, 0) + 1
        else:
            drafts.append(parsed)
    drafts.sort(key=lambda draft: draft.started_at)
    for start in range(0, max(len(drafts), 1), BATCH_SIZE):
        yield Batch(tuple(drafts[start : start + BATCH_SIZE]), dropped=dropped, rejected=rejected)
        dropped, rejected = {}, 0
