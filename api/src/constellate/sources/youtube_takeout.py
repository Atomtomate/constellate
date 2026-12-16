"""The ``youtube-takeout`` adapter: a Google Takeout watch history, one file at a time.

The file is a JSON array with one object per watch, newest first
(``docs/01-data-sources-youtube.md`` §2). It holds no duration, so a watch is a ``start_only``
event at ``time``. YouTube Music rows are in the same file and are stored like any other: the
product is told by ``header``, which stays in ``raw``, never by a URL. A file that is not a
JSON array fails the run.
"""

import logging
import re
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, ClassVar
from urllib.parse import parse_qs, urlparse

from constellate.domain.draft import Batch, CreatorHint, DraftEvent, ItemHint, Ref
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.sources.records import iter_batches

logger = logging.getLogger(__name__)

KEY = "youtube-takeout"

# The English verb; the account's language changes it (docs/01 §2), and a title that does not
# start with it is kept whole and counted in the warning after the file.
_VERB = "Watched "
_AD_LABEL = "From Google Ads"
_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_CHANNEL_PATH = re.compile(r"/channel/(?P<id>[A-Za-z0-9_-]{1,64})")


def _text(record: Mapping[str, Any], name: str) -> str | None:
    """Return a field's text, or None when absent, null or blank; anything else is a TypeError."""
    value = record.get(name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"{name} is not text")
    return value if value.strip() else None


def _video_id(url: str | None) -> str | None:
    """The ``v`` parameter of a watch URL, wherever it stands in the query, if well formed."""
    if url is None:
        return None
    for value in parse_qs(urlparse(url).query).get("v", [])[:1]:
        if _VIDEO_ID.fullmatch(value):
            return value
    return None


def _channel(record: Mapping[str, Any]) -> CreatorHint | None:
    """The first subtitle as a channel; none without its id, since a name is no identity here."""
    subtitles = record.get("subtitles")
    if subtitles is None or subtitles == []:
        return None
    if not isinstance(subtitles, list) or not isinstance(subtitles[0], dict):
        raise TypeError("subtitles is not a list of objects")
    name, url = _text(subtitles[0], "name"), _text(subtitles[0], "url")
    found = _CHANNEL_PATH.fullmatch(urlparse(url).path) if url else None
    if name is None or found is None:
        return None
    ref = Ref("youtube:channel", found["id"])
    return CreatorHint(name, CreatorKind.CHANNEL, CreatorRole.CHANNEL, 0, ref)


def _is_ad(record: Mapping[str, Any]) -> bool:
    details = record.get("details")
    return isinstance(details, list) and any(
        isinstance(d, dict) and d.get("name") == _AD_LABEL for d in details
    )


def _time(record: Mapping[str, Any]) -> datetime:
    parsed = datetime.fromisoformat(record.get("time"))
    if parsed.utcoffset() is None:
        raise ValueError("time has no offset")
    return parsed.astimezone(UTC)


def _record_key(video_id: str | None, started_at: datetime) -> str:
    """Key a watch on its video and its instant, written the one way whatever the record gives.

    The Data Portability path produces the same key for the same watch (``docs/02-domain-model.md``
    §2), and the two may print one instant at different precision or offset, so it is the instant
    in UTC to the millisecond.
    """
    instant = started_at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{started_at.microsecond // 1000:03d}Z"
    return f"google-watch:{video_id or '-'}@{instant}"


def parse_record(record: object, unknown: Counter[str] | None = None) -> DraftEvent | str:
    """Turn one record into a draft, ``"ad"`` for one that is no watch, or raise.

    Raises ``ValueError``, ``TypeError`` or ``OverflowError`` for a record that cannot be a
    draft. When ``unknown`` is given, a stored record whose form this parser does not know adds
    to it, by what was unknown.
    """
    if not isinstance(record, dict):
        raise TypeError("a record is not an object")
    if _is_ad(record):
        return "ad"
    started_at = _time(record)
    title, url = _text(record, "title"), _text(record, "titleUrl")
    video_id = _video_id(url)
    channel = _channel(record)
    subject = title.removeprefix(_VERB).strip() if title else ""
    named = (video_id, subject) if video_id and subject else None
    draft = DraftEvent(
        source=KEY,
        record_key=_record_key(video_id, started_at),
        item_ref=Ref("youtube:video", named[0]) if named else None,
        item_hint=(
            ItemHint(ItemKind.VIDEO, named[1], {}, (channel,) if channel else ()) if named else None
        ),
        started_at=started_at,
        duration_ms=None,
        duration_basis=DurationBasis.START_ONLY,
        raw=record,
    )
    if unknown is not None and (title or url):
        unknown["title"] += not (title and title.startswith(_VERB))
        unknown["url"] += bool(url) and video_id is None
        unknown["details"] += bool(record.get("details"))
    return draft


@dataclass(frozen=True)
class YoutubeTakeoutFile:
    """One Takeout watch-history file's bytes, as a ``SourceAdapter``."""

    data: bytes
    key: ClassVar[str] = KEY
    service: ClassVar[str] = "youtube"

    def fetch(self, cursor: Mapping[str, Any] | None = None) -> Iterator[Batch]:
        """Parse the file and yield its drafts oldest first, in batches; no cursor.

        Parsing is here, not in the constructor, so a corrupt file is a failed run. The owner's
        real file may hold forms this parser has not seen, so once it is read, one warning counts
        the stored records it did not know how to read, by what was unknown; never their content.
        """
        unknown: Counter[str] = Counter()
        yield from iter_batches(self.data, lambda record: parse_record(record, unknown))
        if unknown.total():
            logger.warning(
                "stored records of an unknown form: %d without the 'Watched' verb in the title, "
                "%d with no video id in titleUrl, %d with details other than the ad label",
                unknown["title"],
                unknown["url"],
                unknown["details"],
            )
