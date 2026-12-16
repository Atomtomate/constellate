"""The ``youtube-takeout`` adapter: a Google Takeout watch history, one file at a time.

The file is a JSON array with one object per watch, newest first
(``docs/01-data-sources-youtube.md`` §2). It holds no duration, so a watch is a ``start_only``
event at ``time``. YouTube Music rows are in the same file and are stored like any other: the
product is told by ``header``, which stays in ``raw``, never by a URL.
"""

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar
from urllib.parse import parse_qs, urlparse

from constellate.domain.draft import Batch, CreatorHint, DraftEvent, ItemHint, Ref
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.sources.records import UnknownForm, instant_of, iter_batches, text_of

KEY = "youtube-takeout"

# English, all of them; the account's language changes them (docs/01 §2), and another's go here.
_VERB = "Watched "
_AD_LABEL = "From Google Ads"
# Rows of the history that are no watch, by the verb: a deleted post has no URL to tell it by.
_NO_WATCH = {"Viewed ": "post", "Used ": "app use"}
_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_CHANNEL_PATH = re.compile(r"/channel/(?P<id>[A-Za-z0-9_-]{1,64})")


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
    name, url = text_of(subtitles[0], "name"), text_of(subtitles[0], "url")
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


def _record_key(video_id: str | None, started_at: datetime) -> str:
    """Key a watch on its video and its instant, written the one way whatever the record gives.

    The Data Portability path produces the same key for the same watch (``docs/02-domain-model.md``
    §2), and the two may print one instant at different precision or offset, so it is the instant
    in UTC to the millisecond.
    """
    instant = started_at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{started_at.microsecond // 1000:03d}Z"
    return f"google-watch:{video_id or '-'}@{instant}"


def parse_record(record: object) -> DraftEvent | str:
    """Turn one record into a draft, the reason, such as ``"ad"``, if it is no watch, or raise.

    Raises ``ValueError``, ``TypeError`` or ``OverflowError`` for a record that cannot be a
    draft. One of a form this parser does not know is an ``UnknownForm``: an ad under another
    language's label would be stored as a watch, and a title with its verb left in as the video's.
    """
    if not isinstance(record, dict):
        raise TypeError("a record is not an object")
    if _is_ad(record):
        return "ad"
    title, url = text_of(record, "title"), text_of(record, "titleUrl")
    for verb, reason in _NO_WATCH.items():
        if title and title.startswith(verb):
            return reason
    if record.get("details"):
        raise UnknownForm("details that are not the ad label")
    started_at = instant_of(record, "time")
    if title and not title.startswith(_VERB):
        raise UnknownForm(f"a title that does not start with {_VERB.strip()!r}")
    video_id = _video_id(url)
    if url and video_id is None:
        raise UnknownForm("a titleUrl with no video id")
    channel = _channel(record)
    subject = title.removeprefix(_VERB).strip() if title else ""
    named = (video_id, subject) if video_id and subject else None
    return DraftEvent(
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


@dataclass(frozen=True)
class YoutubeTakeoutFile:
    """One Takeout watch-history file's bytes, as a ``SourceAdapter``."""

    data: bytes
    key: ClassVar[str] = KEY
    service: ClassVar[str] = "youtube"

    def fetch(self, cursor: Mapping[str, Any] | None = None) -> Iterator[Batch]:
        """Parse the file and yield its drafts oldest first, in batches; no cursor."""
        yield from iter_batches(self.data, parse_record)
