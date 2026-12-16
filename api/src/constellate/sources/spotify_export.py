"""The ``spotify-export`` adapter: Spotify's extended streaming history, one file at a time.

A file is a JSON array with one object per play (``docs/01-data-sources-spotify.md`` §1). The
export's ``ts`` is when the stream *ended*, so a play starts at ``ts - ms_played``. A record that
cannot become a draft is counted as rejected and never stops the file; a file that is not a JSON
array fails the run. Audio and video files share the shape, so both take this parser.
"""

import hashlib
import json
import logging
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar

from constellate.domain.draft import Batch, CreatorHint, DraftEvent, ItemHint, Ref
from constellate.domain.matching import name_key
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind

logger = logging.getLogger(__name__)

# Pairing compares every draft with every candidate and the service lock is held per batch.
BATCH_SIZE = 500

KEY = "spotify-export"

# What tells two plays that end in one second apart when neither names an item. A fixed list, not
# the whole record: Spotify adds, drops and re-scales fields between exports, and a re-requested
# export must give a play the key its first copy had (ADR-0003).
_KEY_FIELDS = (
    "ms_played",
    "platform",
    "conn_country",
    "reason_start",
    "reason_end",
    "spotify_track_uri",
    "spotify_episode_uri",
    "audiobook_chapter_uri",
)

_URI = re.compile(r"(?P<namespace>spotify:[a-z]+):(?P<id>[A-Za-z0-9]{1,64})")


@dataclass(frozen=True)
class _Kind:
    """Where one kind of item keeps its URI, title and creator in a record."""

    uri_field: str
    namespace: str
    kind: ItemKind
    title_field: str
    creator_field: str
    creator_kind: CreatorKind
    creator_role: CreatorRole
    creator_ref_namespace: str


_KINDS = (
    _Kind(
        "spotify_track_uri",
        "spotify:track",
        ItemKind.TRACK,
        "master_metadata_track_name",
        "master_metadata_album_artist_name",
        CreatorKind.ARTIST,
        CreatorRole.ALBUM_ARTIST,
        "spotify:artist-name",
    ),
    _Kind(
        "spotify_episode_uri",
        "spotify:episode",
        ItemKind.EPISODE,
        "episode_name",
        "episode_show_name",
        CreatorKind.SHOW,
        CreatorRole.SHOW,
        "spotify:show-name",
    ),
    _Kind(
        "audiobook_chapter_uri",
        "spotify:chapter",
        ItemKind.CHAPTER,
        "audiobook_chapter_title",
        "audiobook_title",
        CreatorKind.SHOW,
        CreatorRole.SHOW,
        "spotify:show-name",
    ),
)


def _text(record: Mapping[str, Any], name: str) -> str | None:
    """Return a field's text, or None when absent, null or blank; anything else is a TypeError."""
    value = record.get(name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"{name} is not text")
    return value if value.strip() else None


def _recognised(record: Mapping[str, Any]) -> tuple[_Kind, str] | None:
    """The first kind whose URI field has its recognised form, with the id it carries."""
    for kind in _KINDS:
        found = _URI.fullmatch(_text(record, kind.uri_field) or "")
        if found and found["namespace"] == kind.namespace:
            return kind, found["id"]
    return None


def _item(record: Mapping[str, Any], kind: _Kind, uri_id: str) -> tuple[Ref, ItemHint] | None:
    """The item a recognised URI names, or None when the record gives it no title."""
    title = _text(record, kind.title_field)
    if title is None:
        return None
    album = _text(record, "master_metadata_album_album_name")
    detail = {"album": album} if album and kind.kind is ItemKind.TRACK else {}
    creators: tuple[CreatorHint, ...] = ()
    if (name := _text(record, kind.creator_field)) is not None:
        ref = Ref(kind.creator_ref_namespace, name_key(name))
        creators = (CreatorHint(name, kind.creator_kind, kind.creator_role, 0, ref),)
    return Ref(kind.namespace, uri_id), ItemHint(kind.kind, title, detail, creators)


def _timestamp(record: Mapping[str, Any]) -> tuple[str, datetime]:
    ts = record.get("ts")
    parsed = datetime.fromisoformat(ts)
    if parsed.utcoffset() is None:
        raise ValueError("ts has no offset")
    return ts, parsed.astimezone(UTC)


def _record_key(found: tuple[_Kind, str] | None, ts: str, record: Mapping[str, Any]) -> str:
    """Key a record on its URI and ``ts``; with no URI, on a digest of ``_KEY_FIELDS`` too.

    ``ts`` is only to the second, so two plays that name no item can end in the same second,
    and a key on ``ts`` alone would drop the second as delivered already.
    """
    if found is not None:
        kind, uri_id = found
        return f"{KEY}:{kind.namespace}:{uri_id}@{ts}"
    told_apart_by = json.dumps([record.get(name) for name in _KEY_FIELDS])
    return f"{KEY}:-@{ts}#{hashlib.sha256(told_apart_by.encode()).hexdigest()[:16]}"


def parse_record(record: object) -> DraftEvent:
    """Turn one record into a draft, or raise ``ValueError``, ``TypeError`` or ``OverflowError``.

    ``offline_timestamp`` is never read: the export changed its unit, and only ``ts`` is
    trusted. It stays in ``raw`` as sent; the IP address does not.
    """
    if not isinstance(record, dict):
        raise TypeError("a record is not an object")
    ts, ended_at = _timestamp(record)
    ms_played = record.get("ms_played")
    if isinstance(ms_played, bool) or not isinstance(ms_played, int):
        raise TypeError("ms_played is not a whole number")
    raw = {k: v for k, v in record.items() if not k.startswith("ip_addr")}
    found = _recognised(record)
    item = _item(record, *found) if found else None
    return DraftEvent(
        source=KEY,
        record_key=_record_key(found, ts, record),
        item_ref=item[0] if item else None,
        item_hint=item[1] if item else None,
        started_at=ended_at - timedelta(milliseconds=ms_played),
        duration_ms=ms_played,
        duration_basis=DurationBasis.MEASURED,
        raw=raw,
        ended_at=ended_at,
    )


@dataclass(frozen=True)
class SpotifyExportFile:
    """One export file's bytes, as a ``SourceAdapter``."""

    data: bytes
    key: ClassVar[str] = KEY
    service: ClassVar[str] = "spotify"

    def fetch(self, cursor: Mapping[str, Any] | None = None) -> Iterator[Batch]:
        """Parse the file and yield its drafts oldest first, in batches; no cursor.

        Parsing is here, not in the constructor, so a corrupt file is a failed run. The rejected
        count rides on the first batch, once; a file with no records still yields one batch.
        """
        records = json.loads(self.data)
        if not isinstance(records, list):
            raise ValueError("the file is not a JSON array")
        drafts: list[DraftEvent] = []
        rejected = 0
        for index, record in enumerate(records):
            try:
                drafts.append(parse_record(record))
            except (ValueError, TypeError, OverflowError) as error:
                rejected += 1
                logger.warning("record %d rejected: %s", index, type(error).__name__)
        drafts.sort(key=lambda draft: draft.started_at)
        for start in range(0, max(len(drafts), 1), BATCH_SIZE):
            yield Batch(tuple(drafts[start : start + BATCH_SIZE]), rejected=rejected)
            rejected = 0
