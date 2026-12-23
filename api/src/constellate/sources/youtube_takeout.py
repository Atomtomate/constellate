"""The ``youtube-takeout`` adapter: a Google Takeout watch history, one file at a time.

The file is a JSON array with one object per watch, newest first
(``docs/01-data-sources-youtube.md`` §2). It holds no duration, so a watch is a ``start_only``
event at ``time``. YouTube Music rows are in the same file and are stored like any other: the
product is told by ``header``, which stays in ``raw``, never by a URL.

Takeout writes a file in the account's language. The parser is told which by the file itself and
refuses one it does not know whole: read in the wrong language, a row can be stored wrongly, and a
later import would find it a duplicate and leave it so.
"""

import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Any, ClassVar
from urllib.parse import parse_qs, urlparse

from constellate.domain.draft import Batch, CreatorHint, DraftEvent, ItemHint, Ref
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.sources.records import UnknownForm, instant_of, iter_batches, text_of

KEY = "youtube-takeout"


@dataclass(frozen=True)
class Language:
    """How Takeout words the rows of a watch history in one account language (docs/01 §2).

    ``control`` is the history's own name in ``activityControls``, which tells the language, and
    ``member`` the name of its file.
    ``no_watch`` holds the openings of rows that are no watch: a deleted post has no URL to tell
    it by. ``watch_without_url`` is whether the verb alone makes a row with no URL a watch.
    """

    control: str
    member: str
    ad_label: str
    verb: str
    watch: re.Pattern[str]
    no_watch: Mapping[str, str]
    watch_without_url: bool


ENGLISH = Language(
    control="YouTube watch history",
    member="watch-history.json",
    ad_label="From Google Ads",
    verb="Watched",
    watch=re.compile(r"Watched (?P<video>.*)", re.DOTALL),
    no_watch={"Viewed ": "post", "Used ": "app use", "Visited ": "visit"},
    watch_without_url=True,
)
# German also closes a row that is no watch with the verb ("Hat Anzeigen ... angesehen"), and how it
# words posts, app use and removed videos is not known: those rows are rejected until a file shows.
GERMAN = Language(
    control="YouTube-Wiedergabeverlauf",
    member="Wiedergabeverlauf.json",
    ad_label="Von Google Anzeigen",
    verb="angesehen",
    watch=re.compile(r"(?P<video>.*)[ \u00a0]angesehen", re.DOTALL),
    no_watch={},
    watch_without_url=False,
)
LANGUAGES = {"English": ENGLISH, "German": GERMAN}

_SITE_ROOT = re.compile(r"https?://(www|music|m)\.youtube\.com/?")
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


def _is_ad(record: Mapping[str, Any], language: Language) -> bool:
    details = record.get("details")
    return isinstance(details, list) and any(
        isinstance(d, dict) and d.get("name") == language.ad_label for d in details
    )


def _no_watch(title: str | None, url: str | None, language: Language) -> str | None:
    """Why a row is no watch: by its URL, the same in every language, then by its opening."""
    if url and urlparse(url).path.startswith("/post/"):
        return "post"
    if url and _SITE_ROOT.fullmatch(url):
        return "visit"
    for opening, reason in language.no_watch.items():
        if title and title.startswith(opening):
            return reason
    return None


def _record_key(video_id: str | None, started_at: datetime) -> str:
    """Key a watch on its video and its instant, written the one way whatever the record gives.

    The Data Portability path produces the same key for the same watch (``docs/02-domain-model.md``
    §2), and the two may print one instant at different precision or offset, so it is the instant
    in UTC to the millisecond.
    """
    instant = started_at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{started_at.microsecond // 1000:03d}Z"
    return f"google-watch:{video_id or '-'}@{instant}"


def language_of(records: object) -> Language:
    """The language a history is written in, by the name its rows give the watch history.

    A ``RuntimeError``, whose text holds no content, unless that is exactly one known language.
    """
    rows = [r for r in records if isinstance(r, dict)] if isinstance(records, list) else []
    lists = [r["activityControls"] for r in rows if isinstance(r.get("activityControls"), list)]
    found = [lang for lang in LANGUAGES.values() if any(lang.control in names for names in lists)]
    if len(found) != 1:
        known = " or ".join(LANGUAGES)
        raise RuntimeError(f"its activityControls do not name the watch history in {known} alone")
    return found[0]


def parse_record(record: object, language: Language) -> DraftEvent | str:
    """Turn one record into a draft, the reason, such as ``"ad"``, if it is no watch, or raise.

    Raises ``ValueError``, ``TypeError`` or ``OverflowError`` for a record that cannot be a
    draft. One of a form this parser does not know is an ``UnknownForm``: an ad under an unknown
    label would be stored as a watch, and a title with its verb left in as the video's. A video
    titled by its own URL is one Takeout could not name, so its watch has no item, and its key
    keeps the id: an item keeps its first title here, so the URL would show for good.
    """
    if not isinstance(record, dict):
        raise TypeError("a record is not an object")
    if _is_ad(record, language):
        return "ad"
    title, url = text_of(record, "title"), text_of(record, "titleUrl")
    if reason := _no_watch(title, url, language):
        return reason
    if record.get("details"):
        raise UnknownForm("details that are not the ad label")
    started_at = instant_of(record, "time")
    watch = language.watch.fullmatch(title) if title else None
    if title and watch is None:
        raise UnknownForm(f"a title without {language.verb!r} in its place")
    if url is None and not language.watch_without_url:
        raise UnknownForm("no titleUrl")
    video_id = _video_id(url)
    if url and video_id is None:
        raise UnknownForm("a titleUrl with no video id")
    channel = _channel(record)
    subject = watch["video"].strip() if watch else ""
    named = (video_id, subject) if video_id and subject and subject != url else None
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
        """Parse the file and yield its drafts oldest first, in batches; no cursor.

        A file whose language is not known fails here, before its first batch.
        """
        language = language_of(json.loads(self.data))
        yield from iter_batches(self.data, partial(parse_record, language=language))
