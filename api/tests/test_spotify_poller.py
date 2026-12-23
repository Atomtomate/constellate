"""Tests for the ``spotify-poller`` source, on a Spotify and a clock that are simulated.

``Player`` is both: sleeping moves its clock, and it answers for what its script says the owner did.
So hours of listening are sampled in milliseconds, and the count can be held against the truth.
"""

import io
import json
import logging
from datetime import UTC, datetime, timedelta
from urllib.error import HTTPError, URLError

import pytest
from sqlalchemy import select

from constellate import poll
from constellate.config import settings
from constellate.logging_config import ConstellateFormatter
from constellate.models import CatalogueCache, Observation, Source
from constellate.services.ingest import ingest
from constellate.sources import spotify_poller
from constellate.sources.spotify_export import SpotifyExportFile
from constellate.sources.spotify_poller import KEY, SpotifyPoller
from factories import OWNER

START = datetime(2026, 1, 1, 12, tzinfo=UTC)
TOKEN = "BQDtoken123"
HOUR = 3600


def track(name, length):
    return {
        "uri": f"spotify:track:{name}",
        "name": name,
        "duration_ms": length * 1000,
        "album": {"name": "Album", "artists": [{"name": "Ana"}, {"name": "Second"}]},
        "artists": [{"name": "Ana"}, {"name": "Guest"}],
        "external_ids": {"isrc": "DEA012345678"},
    }


ITEMS = {
    "A": track("A", 213),
    "B": track("B", 900),
    "X": track("X", 7200),
    "E": {**track("E", 3600), "uri": "spotify:episode:E", "show": {"name": "The Show"}},
    "local": {**track("local", 99), "uri": "spotify:local:Ana:Album:Mine:99"},
    "broken": {**track("broken", 99), "name": 7},
    "-": None,
}


class Player:
    """Spotify and the PC's clock.

    The script says what the owner did: ``100 A`` plays A from its start at second 100, ``150 A 50
    paused`` leaves it paused at its second 50, and ``400 -`` stops.
    """

    def __init__(self, script):
        self.script = [line.split() for line in script.split(", ")]
        self.second, self.asked = 0.0, []
        self.sleeps_at, self.wakes_at = None, None
        self.refusals = {}  # by the number of the request, from 1
        self.delays = {}  # the same: seconds an answer is on its way
        self.timestamp = "changed"  # or "asked", or None

    def time_ns(self):
        return round((START.timestamp() + self.second) * 1000) * 1_000_000

    def sleep(self, seconds):
        self.second += seconds
        if self.sleeps_at is not None and self.second > self.sleeps_at:
            self.second, self.sleeps_at = self.wakes_at, None

    def token(self):
        return f"{TOKEN}-{self.second // HOUR}"  # each is good for an hour

    def urlopen(self, request, timeout):
        self.asked.append(self.second)
        assert request.get_header("Authorization") == f"Bearer {self.token()}"
        assert request.full_url.endswith("/v1/me/player?additional_types=track,episode")
        if (refused := self.refusals.get(len(self.asked))) is not None:
            raise refused
        now = self.second
        self.second += self.delays.get(len(self.asked), 0)
        at, name, *more = [s for s in self.script if float(s[0]) <= now][-1]
        if ITEMS[name] is None:
            return io.BytesIO(b"")  # what a 204 carries
        playing = "paused" not in more
        position = float(more[0]) if more else 0
        stamp = {"changed": float(at), "asked": now}.get(self.timestamp)
        state = {
            "is_playing": playing,
            "progress_ms": round((position + (now - float(at)) * playing) * 1000),
            "timestamp": stamp and round((START.timestamp() + stamp) * 1000),
            "context": {"uri": "spotify:playlist:P"},
            "item": ITEMS[name],
        }
        return io.BytesIO(json.dumps(state).encode())


@pytest.fixture
def play(monkeypatch):
    """Make a player and point the adapter at it."""

    def of(script):
        player = Player(script)
        monkeypatch.setattr(spotify_poller, "time", player)
        monkeypatch.setattr(spotify_poller, "urlopen", player.urlopen)
        monkeypatch.setattr(spotify_poller, "access_token", lambda client_id: player.token())
        return player

    return of


def every_five_minutes(player, until, run):
    """Fire ``run`` as the scheduler does: at its next five minutes, late if the PC slept."""
    first = player.second
    while player.second < until:
        run()
        player.second = first + ((player.second - first) // 300 + 1) * 300


def sampled(player, until):
    """What the adapter makes of the script: (title, start, seconds heard, end) of each play."""
    cursor, drafts = None, []

    def run():
        nonlocal cursor
        for batch in SpotifyPoller("client").fetch(cursor):
            cursor = json.loads(json.dumps(batch.cursor))
            drafts.extend(batch.drafts)

    every_five_minutes(player, until, run)
    since = lambda instant: (instant - START).total_seconds()  # noqa: E731
    return [
        (d.item_hint.title, since(d.started_at), d.duration_ms / 1000, since(d.ended_at))
        for d in drafts
    ]


# X plays until second 100, so what follows is met by a sample every 30 s and not by an idle one.
# Each case: what follows, its plays as (start, seconds heard), and how far off the count may be.
CASES = {
    "played-through": ("100 A, 313 B", [(100, 213)], 0),
    "pause": ("100 A, 150 A 50 paused, 250 A 50, 413 B", [(100, 213)], 0),
    "skipped": ("100 A, 160 B", [(100, 60)], 0),
    "restarted": ("100 A, 240 A, 453 B", [(100, 353)], 0),
    "skipped-while-paused": ("100 A, 150 A 50 paused, 500 B", [(100, 50)], 0),
    "jump-forward": ("100 A, 150 A 150, 213 B", [(100, 113)], 0),
    "jump-back": ("100 A, 180 A 20, 373 B", [(100, 273)], 0),
    "jump-back-near-the-end": ("100 A, 305 A 100, 418 B", [(100, 318)], 0),
    "jump-back-in-a-pause": ("100 A, 150 A 50 paused, 320 A 0, 533 B", [(100, 263)], 40),
    "short-jump-back": ("100 A, 180 A 70, 323 B", [(100, 223)], 30),
    "twice-in-a-row": ("100 A, 313 A, 526 B", [(100, 213), (313, 213)], 0),
    "twice-crossfaded": ("100 A, 301 A, 514 B", [(100, 201), (301, 213)], 0),
    "again-later": ("100 A, 313 A 0 paused, 700 A, 913 B", [(100, 213), (700, 213)], 0),
}


@pytest.mark.parametrize("case", CASES)
def test_the_time_listened_is_counted(play, case):
    script, expected, off_by = CASES[case]
    player = play(f"0 X, {script}, 1000 -")
    player.second = 7  # so no sample falls on a change
    player.timestamp = None  # none of this may need it
    first, *plays, last = sampled(player, 1300)
    assert first == ("X", 7, 93, 100)
    assert [(title, started) for title, started, *_ in plays] == [("A", at) for at, _ in expected]
    for (*_, heard, _), (_, true) in zip(plays, expected, strict=True):
        assert abs(heard - true) <= off_by
    title, started, heard, ended = last  # cut off by nothing playing, somewhere between samples
    assert (title, started, heard) == ("B", float(script.split()[-2]), ended - started)
    assert 0 <= ended - 1000 <= 30


@pytest.mark.parametrize(("timestamp", "off_by"), [("changed", 0), (None, 180)])
def test_a_podcast_resumed_in_its_middle_is_not_counted_from_its_start(play, timestamp, off_by):
    player = play("0 -, 1000 E 1800, 1600 A, 1813 -")
    player.timestamp = timestamp
    title, started, heard, ended = sampled(player, 2000)[0]
    assert (title, heard, ended) == ("E", 1600 - started, 1600)
    assert 0 <= started - 1000 <= off_by


def test_a_play_open_when_the_pc_slept_ends_where_it_was_last_seen(play):
    player = play("0 X, 100 A, 28000 B, 32000 -")
    player.sleeps_at, player.wakes_at = 200, 28_500
    _, slept, after = sampled(player, 32_300)
    assert slept == ("A", 100, 80, 180)
    assert after[:2] == ("B", 28_500)


PAUSED = "0 X, 100 A, 150 A 50 paused"
# What the samples see only in part. Each case: the script, how the player differs, its plays.
IN_PART = {
    "resumed": (f"{PAUSED}, 400 -, 2000 A 50, 2163 -", {}, [("A", 100, 50), ("A", 2000, 163)]),
    "restarted": (f"{PAUSED}, 400 -, 2000 A, 2213 -", {}, [("A", 100, 50), ("A", 2000, 213)]),
    "resumed-after-sleep": (
        f"{PAUSED}, 2000 A 50, 2163 -",
        {"sleeps_at": 400, "wakes_at": 1950},
        [("A", 100, 50), ("A", 2000, 163)],
    ),
    "another-resumed": (f"{PAUSED}, 400 B 20, 1200 -", {}, [("A", 100, 50), ("B", 400, 800)]),
    "short-pauses": (
        "0 X, 100 A, 110 A 10 paused, 115 A 10, 130 A 25 paused, 145 A 25, 333 -",
        {},
        [("A", 105, 213)],
    ),
    "played-in-a-pause": (f"{PAUSED}, 340 A 50, 440 A 150 paused, 1000 -", {}, [("A", 100, 150)]),
    "moved-in-a-pause": (f"{PAUSED}, 200 A 140 paused, 1000 -", {}, [("A", 100, 50)]),
    "paused-again": (
        f"{PAUSED}, 160 A 50, 280 A 170 paused, 290 A 170, 333 -",
        {},
        [("A", 100, 213)],
    ),
    "moved-far-and-resumed": (
        "0 X, 100 E, 160 E 60 paused, 230 E 3500 paused, 270 E 3500, 370 -",
        {},
        [("E", 100, 160)],
    ),
    # Asked before a change, and in after it.
    "late": ("0 X, 91 A, 304 -", {"delays": {4: 2}}, [("A", 92, 212)]),
    "late-and-again": (
        "0 X, 88 A, 301 A, 514 -",
        {"delays": {11: 2}},
        [("A", 88, 212), ("A", 302, 212)],
    ),
    "late-in-a-pause": (
        f"{PAUSED}, 331 A 50, 431 A 150 paused, 1000 -",
        {"delays": {7: 4}},
        [("A", 100, 150)],
    ),
    "timestamp-of-the-answer": ("0 -, 100 A, 313 -", {"timestamp": "asked"}, [("A", 100, 213)]),
}


@pytest.mark.parametrize("case", IN_PART)
def test_what_the_samples_see_in_part_is_counted_as_it_was_played(play, case):
    script, differs, expected = IN_PART[case]
    player = play(script)
    for name, value in differs.items():
        setattr(player, name, value)
    plays = [listened[:3] for listened in sampled(player, 2600)]
    assert [listened for listened in plays if listened[0] != "X"] == expected


def test_a_clock_set_back_does_not_silence_the_sampler(play):
    player = play("-9000 X")
    *_, before = SpotifyPoller("client").fetch(None)
    player.second = -HOUR
    first, *_ = SpotifyPoller("client").fetch(before.cursor)
    assert player.asked[len(player.asked) - 9 :][0] == -HOUR + 30
    assert [draft.duration_ms for draft in first.drafts] == [270_000]


def test_it_asks_every_30_s_while_something_plays_and_every_3_min_otherwise(play):
    player = play("0 -, 3600 X, 5400 X 1800 paused")
    sampled(player, 2 * HOUR)
    gaps = [b - a for a, b in zip(player.asked, player.asked[1:], strict=False)]
    assert (set(gaps[:20]), set(gaps[20:80]), set(gaps[80:])) == ({180}, {30}, {180})


@pytest.fixture
def command(monkeypatch, play, session_factory, caplog):
    """Wire ``python -m constellate.poll`` to the test database, and return ``play``."""
    monkeypatch.setattr(settings, "owner_id", OWNER)
    monkeypatch.setattr(settings, "spotify_client_id", "client")
    monkeypatch.setattr(poll, "SessionLocal", session_factory)
    monkeypatch.setattr(poll, "configure_logging", lambda: None)
    monkeypatch.setattr(caplog.handler, "formatter", ConstellateFormatter())
    caplog.set_level(logging.INFO, logger="constellate.poll")
    return play


def last_runs(client):
    (source,) = [s for s in client.get("/sources").json()["items"] if s["key"] == KEY]
    return source["recent_runs"]


def test_a_play_reaches_the_timeline_once_with_its_length_in_the_cache(command, client, session):
    player = command("0 -, 200 A, 413 A, 626 E, 900 -")
    every_five_minutes(player, 1200, lambda: poll.main([KEY]))
    episode, again, song = client.get("/events").json()["items"]
    assert (again["item"]["id"], again["duration_ms"]) == (song["item"]["id"], 213_000)
    assert (song["duration_ms"], song["length_ms"]) == (213_000, 213_000)
    assert (song["item"]["title"], song["item"]["detail"]) == ("A", {"album": "Album"})
    credits = [(c["name"], c["role"]) for e in (song, episode) for c in e["item"]["creators"]]
    assert credits == [("Ana", "album-artist"), ("The Show", "show")]
    assert {run["outcome"] for run in last_runs(client)} == {"ok"}
    seen = session.scalars(select(Observation).order_by(Observation.started_at)).first()
    assert seen.raw["context"] == {"uri": "spotify:playlist:P"}
    assert seen.raw["item"] == {"uri": "spotify:track:A", "name": "A"}
    cached = session.get(CatalogueCache, seen.item_ref_id).payload
    assert (cached["isrc"], cached["artists"]) == ("DEA012345678", ["Ana", "Guest"])


def test_an_export_play_under_another_uri_takes_the_samplers_place(command, client, session):
    every_five_minutes(command("0 X, 100 A, 313 -"), 400, lambda: poll.main([KEY]))
    record = {
        "ts": (START + timedelta(seconds=313)).isoformat(),
        "ms_played": 212_345,
        "spotify_track_uri": "spotify:track:Relinked",
        "master_metadata_track_name": "A",
        "master_metadata_album_artist_name": "ANA",
    }
    ingest(session, SpotifyExportFile(json.dumps([record]).encode()))
    events = client.get("/events").json()["items"]
    assert [event["duration_ms"] for event in events] == [212_345, 100_000]
    assert len({event["item"]["creators"][0]["id"] for event in events}) == 1


def test_a_local_file_has_no_item_and_an_answer_that_is_no_play_is_rejected(command, client):
    player = command("0 local, 100 broken, 200 B, 250 -")
    assert poll.main([KEY]) == 0
    items = [event["item"] for event in client.get("/events").json()["items"]]
    assert [item and item["title"] for item in items] == ["B", None]
    (run,) = last_runs(client)
    assert (run["outcome"], run["counts"]["rejected"]) == ("partial", 1)
    assert player.asked[-1] == 270


def refused(code, reason=None, **headers):
    error = {"status": code, "message": TOKEN, "reason": reason}
    body = io.BytesIO(json.dumps({"error": error}).encode())
    return HTTPError("https://spotify.invalid", code, TOKEN, headers, body)


@pytest.mark.parametrize(
    ("headers", "reason", "until"),
    [
        ({"Retry-After": "82661"}, "QUOTA_EXCEEDED", 82_721),
        ({"Retry-After": "400"}, None, 460),
        ({}, "QUOTA_EXCEEDED", HOUR + 60),
    ],
    ids=["quota", "rate", "no-time-named"],
)
def test_after_a_429_nothing_is_asked_before_the_time_it_names(
    command, client, caplog, headers, reason, until
):
    player = command("0 X")
    player.refusals[3] = refused(429, reason, **headers)
    assert poll.main([KEY]) == 1
    named = f"RuntimeError: Spotify wants a pause until {START + timedelta(seconds=until):%F %H:%M}"
    said = f"{named} UTC: HTTP 429" + (f", {reason}" if reason else "")
    assert last_runs(client)[0]["error"] == said
    assert said in caplog.text
    player.second = until - 1
    assert poll.main([KEY]) == 1
    assert last_runs(client)[0]["error"] == f"{named} UTC"
    assert player.asked == [0, 30, 60]
    player.second = until
    assert poll.main([KEY]) == 0
    assert player.asked[3] == until
    assert [e["duration_ms"] for e in client.get("/events").json()["items"]] == [30_000]


def test_a_429_when_the_token_is_renewed_is_waited_out_too(command, monkeypatch, session):
    def renew(client_id):
        raise refused(429, **{"Retry-After": "600"})

    command("0 X")
    monkeypatch.setattr(spotify_poller, "access_token", renew)
    assert poll.main([KEY]) == 1
    waits_until = (START.timestamp() + 600) * 1000
    assert session.scalars(select(Source.cursor)).one() == {"not_before": waits_until}


def test_a_sample_spotify_fails_to_answer_is_missed_and_not_the_run(command, client):
    player = command("0 X, 100 A, 313 -")
    player.refusals = {3: refused(503), 5: URLError("unreachable"), 6: TimeoutError()}
    every_five_minutes(player, 400, lambda: poll.main([KEY]))
    assert {run["outcome"] for run in last_runs(client)} == {"ok"}
    assert [e["duration_ms"] for e in client.get("/events").json()["items"]] == [213_000, 100_000]


@pytest.mark.parametrize(
    ("error", "shown", "asked"),
    [
        (refused(503), "RuntimeError: Spotify is failing: HTTP 503", 10),
        (URLError(TOKEN), "RuntimeError: URLError (text withheld)", 10),
        (refused(401), "RuntimeError: Spotify refused the request: HTTP 401", 1),
    ],
    ids=["failing", "unreachable", "refused"],
)
def test_a_run_spotify_never_answers_fails_and_says_why_without_the_token(
    command, client, caplog, session, error, shown, asked
):
    player = command("0 X")
    player.refusals = dict.fromkeys(range(1, 11), error)
    assert poll.main([KEY]) == 1
    assert (last_runs(client)[0]["error"], len(player.asked)) == (shown, asked)
    assert TOKEN not in client.get("/sources").text + caplog.text
    assert session.scalars(select(Source.cursor)).one() is None
