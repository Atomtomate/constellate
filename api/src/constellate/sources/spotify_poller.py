"""The ``spotify-poller`` adapter: what Spotify says is playing, sampled for a few minutes.

Fired every five minutes, a run asks ``GET /me/player`` every 30 s while something plays and every
3 min while nothing does (``docs/01-data-sources-spotify.md`` §2), then ends. The play that is open
is the cursor, stored after every sample, so the next run goes on with it; a play becomes a draft
once, when it closes. How one opens, grows and closes is ``docs/02-domain-model.md`` §2's.

Instants and lengths are milliseconds here, as Spotify gives them.
"""

import json
import logging
import re
import time
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from typing import Any, ClassVar
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from constellate.domain.draft import (
    MAX_MS,
    Batch,
    Catalogue,
    CreatorHint,
    DraftEvent,
    ItemHint,
    Ref,
)
from constellate.domain.matching import name_key
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.sources.records import text_of
from constellate.spotify_tokens import access_token, refusal

KEY = "spotify-poller"
PLAYING_MS = 30_000
IDLE_MS = 180_000
RUN_MS = 270_000
# Samples further apart than this, or in the wrong order, did not watch what lay between them: the
# PC slept, or its clock was set. One run that is missed or fails stays inside it.
GAP_MS = 360_000
# An item may end this much before its length, Spotify's longest crossfade.
CROSSFADE_MS = 12_000
# How far a position may run ahead of the time between two samples: the clock is read once the
# answer is in, so a slow answer makes the next stretch look shorter than it was.
LAG_MS = 5_000
# Waited after a 429 that does not say how long.
UNSTATED_WAIT_S = 3600

_URL = "https://api.spotify.com/v1/me/player?additional_types=track,episode"
_TIMEOUT_S = 10
_URI = re.compile(r"(?P<namespace>spotify:(?:track|episode)):(?P<id>[A-Za-z0-9]{1,64})")
# What an item of each namespace is, and its creator, whose ref the export's importer makes alike.
_KINDS = {
    "spotify:track": (
        ItemKind.TRACK,
        CreatorKind.ARTIST,
        CreatorRole.ALBUM_ARTIST,
        "spotify:artist-name",
    ),
    "spotify:episode": (ItemKind.EPISODE, CreatorKind.SHOW, CreatorRole.SHOW, "spotify:show-name"),
}

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _Play:
    """The open play, as the cursor holds it; ``state`` is the answer it opened with."""

    state: dict[str, Any]
    started_at: int
    heard_ms: int
    position_ms: int
    playing: bool


def _changed_at(state: Mapping[str, Any], seen_at: int, now: int) -> int | None:
    """When the playback last changed, by Spotify's ``timestamp``; None if that is no help.

    It is believed only between the two samples, and not in the last seconds: there it may be the
    time of the answer, which Spotify once documented it to be.
    """
    stamp = state.get("timestamp") or 0
    return stamp if seen_at <= stamp <= now - LAG_MS else None


def _opened(state: Mapping[str, Any], seen_at: int, now: int, *, silent: bool) -> _Play | None:
    """The play a sample finds that was not there at ``seen_at``; None if no item is playing.

    It began its position ago, if that fits since then; if not, it was resumed in its middle when
    the playback last changed. After a ``silent`` sample, one at which nothing played, a change
    later than its position says means that it was resumed as well.
    """
    if not state.get("is_playing") or not state.get("item"):
        return None
    position = state.get("progress_ms") or 0
    changed_at = _changed_at(state, seen_at, now)
    began = changed_at or now
    if position <= now - seen_at + LAG_MS:
        began = max(seen_at, now - position, changed_at or 0 if silent else 0)
    return _Play(dict(state), began, now - began, position, True)


def _step(
    play: _Play | None, state: Mapping[str, Any], seen_at: int, now: int
) -> tuple[tuple[_Play, int] | None, _Play | None]:
    """What one sample does: the play it closes with the instant it ended, and the open one."""
    elapsed = now - seen_at
    if not 0 <= elapsed <= GAP_MS:
        return (play, seen_at) if play else None, _opened(state, now, now, silent=True)
    begun = _opened(state, seen_at, now, silent=play is None or not play.playing)
    if play is None:
        return None, begun
    position = state.get("progress_ms") or 0
    moved = position - play.position_ms
    left = max(0, (play.state["item"].get("duration_ms") or MAX_MS) - play.position_ms)
    ran = elapsed if play.playing else 0
    again = moved < 0 and position <= elapsed + LAG_MS and left <= ran + CROSSFADE_MS
    if (state.get("item") or {}).get("uri") == play.state["item"].get("uri") and not again:
        playing = bool(state.get("is_playing"))
        if moved < 0:
            moved = ran
        elif not play.playing:
            # Further than there was time to play is a jump; a play paused again had until then.
            changed_at = _changed_at(state, seen_at, now)
            room = changed_at - seen_at if changed_at and not playing else elapsed
            if moved > room + LAG_MS:
                moved = now - changed_at if changed_at and playing else 0
        heard = play.heard_ms + min(moved, elapsed)
        return None, replace(play, heard_ms=heard, position_ms=position, playing=playing)
    ended_at = begun.started_at if begun else now
    if play.playing:
        ended_at = min(ended_at, seen_at + left)
        play = replace(play, heard_ms=play.heard_ms + ended_at - seen_at)
    return (play, ended_at), begun


def _item(item: Mapping[str, Any]) -> tuple[Ref, ItemHint] | None:
    """The item as the export names it, so the two agree; None for a local file."""
    found, title = _URI.fullmatch(item.get("uri") or ""), text_of(item, "name")
    if not found or title is None:
        return None
    kind, creator_kind, role, names = _KINDS[found["namespace"]]
    album = item.get("album") or {}
    credited = item.get("show") if kind is ItemKind.EPISODE else (album.get("artists") or [{}])[0]
    creators: tuple[CreatorHint, ...] = ()
    if (name := text_of(credited or {}, "name")) is not None:
        creators = (CreatorHint(name, creator_kind, role, 0, Ref(names, name_key(name))),)
    label = text_of(album, "name")
    detail = {"album": label} if label else {}
    return Ref(found["namespace"], found["id"]), ItemHint(kind, title, detail, creators)


def _draft(play: _Play, ended_at: int) -> DraftEvent:
    """A closed play as a draft; ``raw`` is the answer it opened with, less the catalogue facts."""
    item = play.state["item"]
    named = _item(item)
    facts = Catalogue(
        length_ms=item.get("duration_ms"),
        isrc=(item.get("external_ids") or {}).get("isrc"),
        artists=tuple(artist["name"] for artist in item.get("artists") or ()),
    )
    return DraftEvent(
        source=KEY,
        record_key=f"{KEY}:{item['uri'] if named else '-'}@{play.started_at}",
        item_ref=named[0] if named else None,
        item_hint=named[1] if named else None,
        started_at=_instant(play.started_at),
        duration_ms=play.heard_ms,
        duration_basis=DurationBasis.MEASURED,
        raw={**play.state, "item": {"uri": item.get("uri"), "name": item.get("name")}},
        catalogue=facts if named else None,
        ended_at=_instant(ended_at),
    )


def _batch(closed: tuple[_Play, int] | None, cursor: Mapping[str, Any]) -> Batch:
    if closed is None:
        return Batch((), cursor)
    try:
        return Batch((_draft(*closed),), cursor)
    except (ValueError, TypeError, LookupError, AttributeError) as error:
        logger.warning("a play was rejected: %s", type(error).__name__)
        return Batch((), cursor, rejected=1)


@dataclass(frozen=True)
class SpotifyPoller:
    """The owner's playback, as a ``SourceAdapter``; ``client_id`` is the owner's Spotify app."""

    client_id: str
    key: ClassVar[str] = KEY
    service: ClassVar[str] = "spotify"

    def fetch(self, cursor: Mapping[str, Any] | None = None) -> Iterator[Batch]:
        """Sample until the run is over, yielding the cursor after each sample.

        A sample that finds Spotify unreachable is missed and the next one is asked for; only a run
        that ends that way fails. A 429 ends the run at once, and no run asks again before the time
        it names.
        """
        held, started = dict(cursor or {}), _now()
        if started < held.get("not_before", 0):
            raise RuntimeError(f"Spotify wants a pause until {_shown(held['not_before'])}")
        play = _Play(**held["open"]) if held.get("open") else None
        seen_at = held.get("seen_at")
        due = started if seen_at is None else min(seen_at, started) + _interval(play)
        missed: Exception | None = None
        while due <= started + RUN_MS:
            time.sleep(max(0, due - _now()) / 1000)
            missed = None
            try:
                # Per sample: the PC may have slept past the last one's hour.
                state = _ask(access_token(self.client_id))
            except HTTPError as error:
                refused = refusal(error)
                if error.code == 429:
                    not_before = _now() + _wait_s(error) * 1000
                    yield Batch((), {**held, "not_before": not_before})
                    until = _shown(not_before)
                    raise RuntimeError(f"Spotify wants a pause until {until}: {refused}") from None
                if error.code < 500:
                    raise RuntimeError(f"Spotify refused the request: {refused}") from None
                missed = RuntimeError(f"Spotify is failing: {refused}")
            except OSError as error:
                missed = error
            if missed:
                due = _now() + PLAYING_MS
                continue
            now = _now()
            closed, play = _step(play, state, now if seen_at is None else seen_at, now)
            seen_at = now
            held = {"seen_at": now, "open": asdict(play) if play else None}
            yield _batch(closed, held)
            due = now + _interval(play)
        if missed:
            raise missed


def _interval(play: _Play | None) -> int:
    return PLAYING_MS if play and play.playing else IDLE_MS


def _ask(token: str) -> dict[str, Any]:
    """What is playing; empty when Spotify answers 204, which has no body."""
    request = Request(_URL, headers={"Authorization": f"Bearer {token}"})
    with urlopen(request, timeout=_TIMEOUT_S) as answer:
        return json.loads(answer.read() or b"{}")


def _wait_s(error: HTTPError) -> int:
    stated = error.headers.get("Retry-After") or ""
    return int(stated) if stated.isdecimal() else UNSTATED_WAIT_S


def _instant(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, UTC)


def _shown(ms: int) -> str:
    return f"{_instant(ms):%Y-%m-%d %H:%M} UTC"


def _now() -> int:
    return time.time_ns() // 1_000_000
