"""The ``youtube-data-api`` adapter: what YouTube says of a video, asked by ``videos.list``.

The call, its cost and the fifty ids it takes are ``docs/01-data-sources-youtube.md`` §4's. It
answers for the cache only: a title or a channel comes from the owner's own record, never from here
(``docs/02-domain-model.md`` §4).
"""

import json
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import timedelta
from itertools import batched
from typing import Any, ClassVar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from pydantic import SecretStr, TypeAdapter, ValidationError

from constellate.domain.draft import MAX_MS, Catalogue

IDS_PER_CALL = 50
_URL = "https://www.googleapis.com/youtube/v3/videos"
_TIMEOUT_S = 30
_DURATION = TypeAdapter(timedelta)


def _length_ms(duration: object) -> int | None:
    """An ISO 8601 duration in milliseconds; none where it is no length.

    A stream that is live or upcoming reports ``P0D``, and a zero stored as a length would cap the
    watch at nothing. One longer than the column holds is unknown too: raising would fail the same
    call on every run.
    """
    try:
        ms = _DURATION.validate_python(duration) // timedelta(milliseconds=1)
    except ValidationError:
        return None
    return ms if 0 < ms <= MAX_MS else None


def _facts(video: Mapping[str, Any]) -> Catalogue:
    snippet = video.get("snippet", {})
    return Catalogue(
        length_ms=_length_ms(video.get("contentDetails", {}).get("duration")),
        payload={
            "category_id": snippet.get("categoryId"),
            "published_at": snippet.get("publishedAt"),
        },
    )


def _reason(error: HTTPError) -> str:
    """Google's one-word reason, such as ``quotaExceeded``; empty if it gives none.

    Letters only: the answer is not ours, and a word with a digit in it could be the key.
    """
    try:
        reason = json.load(error)["error"]["errors"][0]["reason"]
    except (ValueError, LookupError, TypeError):
        return ""
    return f", {reason}" if isinstance(reason, str) and reason.isalpha() else ""


@dataclass(frozen=True)
class YoutubeDataApi:
    """YouTube's catalogue under the owner's key, as a ``CatalogueAdapter``."""

    api_key: SecretStr
    key: ClassVar[str] = "youtube-data-api"
    service: ClassVar[str] = "youtube"
    namespace: ClassVar[str] = "youtube:video"

    def lookup(self, values: Sequence[str]) -> Iterator[Mapping[str, Catalogue | None]]:
        """Ask for fifty videos a call; one the answer leaves out is gone or private, so None."""
        for ids in batched(values, IDS_PER_CALL, strict=False):
            found = {video["id"]: _facts(video) for video in self._videos(ids)}
            yield {video_id: found.get(video_id) for video_id in ids}

    def _videos(self, ids: Sequence[str]) -> list[dict[str, Any]]:
        # The key goes in a header: a URL is what an error's text and a proxy's log quote.
        query = urlencode({"part": "contentDetails,snippet", "id": ",".join(ids)})
        headers = {"X-Goog-Api-Key": self.api_key.get_secret_value()}
        try:
            with urlopen(Request(f"{_URL}?{query}", headers=headers), timeout=_TIMEOUT_S) as answer:
                # Without "items" this raises: an answer of another shape is not fifty videos gone.
                return json.load(answer)["items"]
        except HTTPError as error:
            raise RuntimeError(
                f"YouTube refused the request: HTTP {error.code}{_reason(error)}"
            ) from None
