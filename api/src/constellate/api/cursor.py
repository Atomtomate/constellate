"""The timeline's page cursor: base64url JSON of the last row's ``(started_at, id)``.

Opaque to a client. A cursor is accepted only if it decodes to exactly what ``encode`` would
write for the position it names, so a hand-made one, a padded one or one with another UTC offset
is refused, and nothing out of range reaches a query.
"""

import base64
import datetime as dt
import json
import uuid

from constellate.services.errors import Malformed

#: The longest cursor ``encode`` writes is well under this; a longer one is not ours.
MAX_CHARS = 128


def encode(started_at: dt.datetime, event_id: uuid.UUID) -> str:
    """Write the position of a row, an aware UTC instant and its id."""
    text = json.dumps([started_at.astimezone(dt.UTC).isoformat(), str(event_id)])
    return base64.urlsafe_b64encode(text.encode()).rstrip(b"=").decode()


def decode(cursor: str) -> tuple[dt.datetime, uuid.UUID]:
    """Read a cursor back, or raise ``Malformed`` for anything ``encode`` would not have made."""
    try:
        pair = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        started_at = dt.datetime.fromisoformat(pair[0])
        if started_at.utcoffset() is None:
            # Converting a naive instant asks the host's clock rules, which raise on Windows.
            raise ValueError("a naive instant")
        position = started_at.astimezone(dt.UTC), uuid.UUID(pair[1])
    except (ValueError, TypeError, AttributeError, IndexError, KeyError, OverflowError):
        raise Malformed("The cursor is not one this API issued") from None
    if encode(*position) != cursor:
        raise Malformed("The cursor is not one this API issued")
    return position
