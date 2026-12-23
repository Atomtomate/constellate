"""The ``lastfm-scrobbles`` adapter: what the owner scrobbled since the last poll.

It reads Last.fm's ``user.getRecentTracks`` (``docs/01-data-sources-spotify.md`` §3 and §6). The
documentation and the live service disagree about the answer's shape, so both are read: an
attribute stands beside the other fields or under ``@attr``, a name is text or an object's
``#text``, and a page of one row holds that row instead of a list.
"""

import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from pydantic import SecretStr

from constellate.domain.draft import Batch, CreatorHint, DraftEvent, ItemHint, Ref
from constellate.domain.matching import ARTIST_REF_NAMESPACE, NAME_REF_NAMESPACE, name_key
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.sources.records import batches_of, text_of

KEY = "lastfm-scrobbles"
_API = "https://ws.audioscrobbler.com/2.0/"
_ROWS_PER_PAGE = 200  # the most a page gives
_TIMEOUT_SECONDS = 30
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

# How far back the first poll reads. What is older is the export's to bring, and the terms allow
# storage only for a time.
_FIRST_LOOK_BACK = timedelta(days=30)
# How far before the newest scrobble a later poll starts: a play made offline is scrobbled once the
# device is online again, with the time it was played.
_OVERLAP = timedelta(days=1)

# What Last.fm's error codes mean for this request, where the owner can do something about it.
_REFUSALS = {
    6: "it does not accept the user name",
    10: "the API key is not valid",
    12: "it is open to paying accounts only",
    17: "it wants a sign-in, so the profile may hide its listening",
    26: "the API key is suspended",
    29: "too many requests",
}


def _attribute(thing: Mapping[str, Any], name: str) -> object:
    return {**thing, **(thing.get("@attr") or {})}.get(name)


def _name_in(value: object) -> str | None:
    return text_of(value if isinstance(value, dict) else {"#text": value}, "#text")


def parse_scrobble(row: object) -> DraftEvent:
    """Turn one row into a draft, or raise ``ValueError``, ``TypeError`` or ``OverflowError``.

    The terms exclude images and links to them, so ``raw`` leaves them out. The artist carries the
    export's ref, without which a name never finds the item an export made.
    """
    if not isinstance(row, dict):
        raise TypeError("a scrobble is not an object")
    artist, title = _name_in(row.get("artist")), text_of(row, "name")
    if artist is None or title is None:
        raise ValueError("a scrobble names no track")
    uts = int(_attribute(row.get("date") or {}, "uts"))
    name = f"{name_key(artist)}|{name_key(title)}"
    album = _name_in(row.get("album"))
    credit = CreatorHint(
        artist,
        CreatorKind.ARTIST,
        CreatorRole.ARTIST,
        0,
        Ref(ARTIST_REF_NAMESPACE, name_key(artist)),
    )
    return DraftEvent(
        source=KEY,
        record_key=f"lastfm:{name}@{uts}",
        item_ref=Ref(NAME_REF_NAMESPACE, name),
        item_hint=ItemHint(ItemKind.TRACK, title, {"album": album} if album else {}, (credit,)),
        started_at=_EPOCH + timedelta(seconds=uts),
        duration_ms=None,
        duration_basis=DurationBasis.TO_END,
        raw={k: v for k, v in row.items() if k != "image"},
    )


@dataclass(frozen=True)
class LastfmScrobbles:
    """One Last.fm user's scrobbles, as a ``SourceAdapter``; the cursor is the newest one's time.

    The terms cap what may be held at 50 MB; ``max_held_bytes`` stays clear of it, because the
    store's own size for a record is an estimate.
    """

    user: str
    api_key: SecretStr
    key: ClassVar[str] = KEY
    service: ClassVar[str] = "spotify"
    max_held_bytes: ClassVar[int] = 40 * 1024 * 1024

    def fetch(self, cursor: Mapping[str, Any] | None = None) -> Iterator[Batch]:
        """Yield the scrobbles since the cursor, oldest first, each batch with its own cursor."""
        newest = cursor["uts"] if cursor else None
        start = (
            datetime.now(UTC) - _FIRST_LOOK_BACK
            if newest is None
            else _EPOCH + timedelta(seconds=newest) - _OVERLAP
        )
        for batch in batches_of(self._rows(int(start.timestamp())), parse_scrobble):
            if batch.drafts:
                last = int(batch.drafts[-1].started_at.timestamp())
                newest = max(last, newest or last)
            yield replace(batch, cursor=None if newest is None else {"uts": newest})

    def _rows(self, since: int) -> list[object]:
        """Read every page, the newest scrobble first, without the track playing now.

        From the first page up: a scrobble that arrives meanwhile then repeats a row, which its
        record key absorbs, where reading from the last page down would lose one.
        """
        rows: list[object] = []
        page = pages = 1
        while page <= pages:
            answer = self._ask(since, page)
            found = answer.get("track", [])
            rows += found if isinstance(found, list) else [found]
            pages = int(_attribute(answer, "totalPages"))
            page += 1
        return [
            row
            for row in rows
            if not (isinstance(row, dict) and _attribute(row, "nowplaying") == "true")
        ]

    def _ask(self, since: int, page: int) -> Mapping[str, Any]:
        """Ask for one page. What it raises names neither the URL nor the key in it."""
        query = {
            "method": "user.getRecentTracks",
            "user": self.user,
            "api_key": self.api_key.get_secret_value(),
            "format": "json",
            "limit": _ROWS_PER_PAGE,
            "from": since,
            "page": page,
        }
        request = Request(f"{_API}?{urlencode(query)}", headers={"User-Agent": "listening-log"})
        try:
            with urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
                status, body = response.status, response.read()
        except HTTPError as error:  # its body says why
            with error:
                status, body = error.status, error.read()
        except OSError as error:
            raise RuntimeError(f"Last.fm was not reached: {type(error).__name__}") from None
        try:
            answer = json.loads(body)
        except ValueError:
            raise RuntimeError(f"Last.fm gave no JSON, with HTTP status {status}") from None
        if "error" in answer:
            code = int(answer["error"])
            raise RuntimeError(f"Last.fm refused: {_REFUSALS.get(code, f'error {code}')}")
        return answer["recenttracks"]
