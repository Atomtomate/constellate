"""The ``spotify-export`` adapter: Spotify's extended streaming history, one file at a time.

A file is a JSON array with one object per play (``docs/01-data-sources-spotify.md`` §1). The
export's ``ts`` is when the stream *ended*, so a play starts at ``ts - ms_played``, unless it was
made offline. A record that cannot become a draft is counted as rejected and never stops the file.
Audio and video files share the shape, so both take this parser.
"""

import re
from collections import defaultdict
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar

from constellate.domain.draft import Batch, CreatorHint, DraftEvent, ItemHint, Ref
from constellate.domain.matching import name_key
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.sources.records import instant_of, iter_batches, text_of

KEY = "spotify-export"

# The day Spotify opened: an older stamp is a device's clock reset, or the 0 written for none.
_OPENED = datetime(2008, 10, 7, tzinfo=UTC).timestamp()
# The export went from seconds to milliseconds; in seconds this would be the year 5138.
_FIRST_MS_STAMP = 10**11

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


def _recognised(record: Mapping[str, Any]) -> tuple[_Kind, str] | None:
    """The first kind whose URI field has its recognised form, with the id it carries."""
    for kind in _KINDS:
        found = _URI.fullmatch(text_of(record, kind.uri_field) or "")
        if found and found["namespace"] == kind.namespace:
            return kind, found["id"]
    return None


def _item(record: Mapping[str, Any], kind: _Kind, uri_id: str) -> tuple[Ref, ItemHint] | None:
    """The item a recognised URI names, or None when the record gives it no title."""
    title = text_of(record, kind.title_field)
    if title is None:
        return None
    album = text_of(record, "master_metadata_album_album_name")
    detail = {"album": album} if album and kind.kind is ItemKind.TRACK else {}
    creators: tuple[CreatorHint, ...] = ()
    if (name := text_of(record, kind.creator_field)) is not None:
        ref = Ref(kind.creator_ref_namespace, name_key(name))
        creators = (CreatorHint(name, kind.creator_kind, kind.creator_role, 0, ref),)
    return Ref(kind.namespace, uri_id), ItemHint(kind.kind, title, detail, creators)


def _record_key(found: tuple[_Kind, str] | None, ts: datetime, ms_played: int) -> str:
    """Key a record on its URI (``-`` for none), its ``ts`` as an instant and its ``ms_played``.

    No other field: Spotify adds, drops and re-scales them between exports, and a re-requested
    export must give a play the key its first copy had (ADR-0003, ``docs/02-domain-model.md`` §2).
    """
    uri = f"{found[0].namespace}:{found[1]}" if found else "-"
    return f"{KEY}:{uri}@{ts:%Y-%m-%dT%H:%M:%SZ}/{ms_played}"


def _span(
    record: Mapping[str, Any], ts: datetime, ms_played: int
) -> tuple[datetime, datetime | None]:
    """When a play started, and when it was seen to end.

    ``ts`` is when Spotify learned of the end. For a play made offline that is when the device
    was next online, so the start is the device's own ``offline_timestamp`` and nobody saw the
    end. A stamp too late for the play to have ended by ``ts`` is not believed.
    """
    derived = ts - timedelta(milliseconds=ms_played)
    stamp = record.get("offline_timestamp")
    if record.get("offline") is True and isinstance(stamp, int):
        # To the second, so that one play starts alike in an export of either unit.
        seconds = stamp // 1000 if stamp >= _FIRST_MS_STAMP else stamp
        if _OPENED <= seconds <= derived.timestamp():
            return datetime.fromtimestamp(seconds, UTC), None
    return derived, ts


def parse_record(record: object) -> DraftEvent:
    """Turn one record into a draft, or raise ``ValueError``, ``TypeError`` or ``OverflowError``.

    ``raw`` is the record as sent, without the IP address.
    """
    if not isinstance(record, dict):
        raise TypeError("a record is not an object")
    ts = instant_of(record, "ts")
    ms_played = record.get("ms_played")
    if isinstance(ms_played, bool) or not isinstance(ms_played, int):
        raise TypeError("ms_played is not a whole number")
    raw = {k: v for k, v in record.items() if not k.startswith("ip_addr")}
    found = _recognised(record)
    item = _item(record, *found) if found else None
    started_at, ended_at = _span(record, ts, ms_played)
    return DraftEvent(
        source=KEY,
        record_key=_record_key(found, ts, ms_played),
        item_ref=item[0] if item else None,
        item_hint=item[1] if item else None,
        started_at=started_at,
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

        Rows that share a key and differ anywhere are plays of their own, such as one song
        looped offline and reported at once: each after the first is keyed with its place among
        them. A row that repeats another in every field keeps that one's key.
        """
        rows: dict[str, list[Mapping[str, Any]]] = defaultdict(list)

        def parse(record: object) -> DraftEvent:
            draft = parse_record(record)
            alike = rows[draft.record_key]
            if draft.raw not in alike:
                alike.append(draft.raw)
            place = alike.index(draft.raw) + 1
            return draft if place == 1 else replace(draft, record_key=f"{draft.record_key}#{place}")

        yield from iter_batches(self.data, parse)
