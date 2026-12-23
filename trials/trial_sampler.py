"""Invent a month of listening, let the real sampler watch it, then import that month's export.

usage: [STAMP=changed|asked|none] python trial_sampler.py <api folder to test> <work folder> <seed> [days]

Run it with a venv that has the package's dependencies and PYTHONPATH=<api folder>/src. Nothing here
is real: no request is made, the clock is invented, and the database is a throwaway file.
"""

import json
import os
import random
import sqlite3
import subprocess
import sys
import uuid
from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

API, WORK, SEED = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
DAYS = int(sys.argv[4]) if len(sys.argv) > 4 else 30
# What Spotify's `timestamp` turns out to be: when the playback last changed, as its reference says,
# when it was asked, or nothing.
STAMP = os.environ.get("STAMP", "changed")
WORK.mkdir(parents=True, exist_ok=True)
DB = WORK / f"sampler-{SEED}.db"
DB.unlink(missing_ok=True)
os.environ["CONSTELLATE_DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["CONSTELLATE_OWNER_ID"] = str(uuid.UUID(int=1))
subprocess.run(
    [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=API, check=True, capture_output=True
)

from constellate.db import SessionLocal  # noqa: E402
from constellate.domain.draft import Batch  # noqa: E402
from constellate.importers import spotify_export  # noqa: E402
from constellate.services.ingest import ingest  # noqa: E402
from constellate.sources import spotify_poller as poller  # noqa: E402

SECOND, MINUTE, HOUR = 1000, 60_000, 3_600_000
START = int(datetime(2026, 1, 5, tzinfo=UTC).timestamp() * 1000)
rng = random.Random(SEED)


@dataclass
class Play:
    """One play as it was really heard: stretches of clock time, each from a position."""

    item: dict
    parts: list[tuple[int, int, int]] = field(default_factory=list)  # clock, position, length
    end: int = 0

    @property
    def heard(self) -> int:
        return sum(ms for _, _, ms in self.parts)

    @property
    def begin(self) -> int:
        return self.parts[0][0]


def make_item(n: int, episode: bool) -> dict:
    kind = "episode" if episode else "track"
    ident = "".join(rng.choices("ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijk0123456789", k=22))
    item = {
        "uri": f"spotify:{kind}:{ident}",
        "name": f"{kind} {n}",
        "duration_ms": rng.randint(1500, 4000) * SECOND if episode else rng.randint(95, 420) * SECOND,
    }
    if episode:
        return {**item, "show": {"name": f"Show {n % 7}"}}
    by = [{"name": f"Artist {n % 60}"}]
    return {**item, "album": {"name": "Album", "artists": by}, "artists": by}


tracks = [make_item(n, False) for n in range(400)]
episodes = [make_item(n, True) for n in range(12)]
left_at = dict.fromkeys((e["uri"] for e in episodes), 0)


def listen(clock: int, item: dict, position: int = 0) -> tuple[Play, int]:
    """Play one item from a clock time on, with what people do to it; return it and its end."""
    play, length = Play(item), item["duration_ms"]
    position = position or left_at.get(item["uri"], 0)
    stop = length
    if rng.random() < 0.18:
        stop = min(length, position + rng.randint(2, 90) * SECOND)
    elif item["uri"] in left_at:
        stop = min(length, position + rng.randint(5, 30) * MINUTE)
    while position < stop:
        run = stop - position
        act = rng.random()
        if act < 0.18:
            run = rng.randint(1, run)
        play.parts.append((clock, position, run))
        clock, position = clock + run, position + run
        if position >= stop:
            break
        if act < 0.10:  # a pause, from a few seconds to twenty minutes
            clock += int(rng.expovariate(1 / (3 * MINUTE))) + 2 * SECOND
            if rng.random() < 0.15:  # moved on while it was paused
                position = min(stop, position + rng.randint(10, 600) * SECOND)
                play.parts.append((clock, position, 0))
                clock += rng.randint(2, 200) * SECOND
        elif act < 0.15:  # a jump on
            position = min(stop, position + rng.randint(10, 120) * SECOND)
        else:  # a jump back
            position = max(0, position - rng.randint(10, 60) * SECOND)
    play.end = clock
    if item["uri"] in left_at:
        left_at[item["uri"]] = 0 if position >= length else position
    return play, clock


# What was heard, and when nothing played whether the player still showed the last item, paused.
plays: list[Play] = []
shown_until: dict[int, int] = {}
clock = START + 7 * HOUR
resumed = 0
while clock < START + DAYS * 24 * HOUR:
    if plays and 0 < (at := sum(plays[-1].parts[-1][1:])) < plays[-1].item["duration_ms"] - 5000:
        if plays[-1].item["uri"] not in left_at and rng.random() < 0.6:
            play, clock = listen(clock, plays[-1].item, at)
            plays.append(play)
            resumed += 1
            clock += rng.randint(0, 900)
    for _ in range(rng.randint(2, 18)):
        item = rng.choice(episodes) if rng.random() < 0.06 else rng.choice(tracks)
        again = 1 + (rng.random() < 0.05)
        for _ in range(again):
            play, clock = listen(clock, item)
            if play.parts:
                plays.append(play)
            clock += rng.randint(0, 900)
    if plays:
        last = plays[-1]
        whole = sum(last.parts[-1][1:]) >= last.item["duration_ms"]
        if not whole and rng.random() < 0.5:
            shown_until[id(last)] = last.end = clock = clock + 12 * MINUTE
    clock += int(rng.expovariate(1 / (170 * MINUTE))) + 4 * MINUTE

# The PC is on from about 8 to 23 o'clock, and sleeps now and then in between.
awake: list[tuple[int, int]] = []
for day in range(DAYS):
    on = START + day * 24 * HOUR + 8 * HOUR + rng.randint(-60, 60) * MINUTE
    off = START + day * 24 * HOUR + 23 * HOUR + rng.randint(-60, 40) * MINUTE
    while on < off:
        until = min(off, on + int(rng.expovariate(1 / (7 * HOUR))) + 20 * MINUTE)
        awake.append((on, until))
        on = until + rng.randint(10, 120) * MINUTE


def is_awake(at: int) -> bool:
    return any(on <= at < off for on, off in awake)


# ------------------------------------------------------------------------------- the sampler
now = START
index = 0
asked = 0
questions: list[int] = []


def state_at(at: int) -> dict:
    """What Spotify would answer at a moment."""
    global index
    while index and plays[index].begin > at:
        index -= 1
    while index + 1 < len(plays) and plays[index + 1].begin <= at:
        index += 1
    play = plays[index]
    if at < play.begin:
        return {}
    for n, (began, position, ms) in enumerate(play.parts):
        if began <= at < began + ms:
            return answer(play, True, position + at - began, began)
        after = play.parts[n + 1][0] if n + 1 < len(play.parts) else None
        if at >= began + ms and (after is None or at < after):
            if after is None and at >= max(play.end, shown_until.get(id(play), 0)):
                return {}
            return answer(play, False, position + ms, began + ms)
    return {}


def answer(play: Play, playing: bool, position: int, changed: int) -> dict:
    return {
        "device": {"name": "Phone", "type": "Smartphone"},
        "is_playing": playing,
        "progress_ms": position,
        "timestamp": {"changed": changed, "asked": questions[-1], "none": None}[STAMP],
        "currently_playing_type": play.item["uri"].split(":")[1],
        "item": play.item,
    }


def sleep(seconds: float) -> None:
    """Wait; if the PC falls asleep meanwhile, the wait ends when it wakes."""
    global now
    now += round(seconds * 1000)
    if not is_awake(now):
        now = min((on for on, _ in awake if on > now), default=now)


def ask(token: str) -> dict:
    global asked, now
    asked += 1
    now += rng.randint(60, 400)
    if rng.random() < 0.004:
        raise OSError("no network")
    questions.append(now - rng.randint(50, 2500))
    return json.loads(json.dumps(state_at(questions[-1])))


poller.time = SimpleNamespace(sleep=sleep, time_ns=lambda: now * 1_000_000)
poller._ask = ask
poller.access_token = lambda client_id, **more: "token"

cursor, batches, failed = None, [], 0
tick = START
while tick < START + DAYS * 24 * HOUR:
    if is_awake(tick) and tick >= now:
        now = tick + rng.randint(0, 3000)
        try:
            for batch in poller.SpotifyPoller("client").fetch(cursor):
                cursor = json.loads(json.dumps(dict(batch.cursor)))
                if batch.drafts or batch.rejected:
                    batches.append(batch)
        except OSError:
            failed += 1
    tick += 5 * MINUTE
drafts = [draft for batch in batches for draft in batch.drafts]


def ms(moment: datetime) -> int:
    return round(moment.timestamp() * 1000)


# ----------------------------------------------------------------------- the sampler on its own
problems = 0


def check(label: str, good: bool, detail: object = "") -> None:
    global problems
    problems += not good
    print(f"  {'ok  ' if good else 'FAIL'} {label} {detail}")


def seen(play: Play) -> int:
    """How much of a play was heard while the PC was on."""
    return sum(
        max(0, min(began + part, off) - max(began, on))
        for began, _, part in play.parts
        for on, off in awake
    )


print(f"{DAYS} days, {len(plays)} plays, {asked} requests, {failed} runs without network")
true_ms, log_ms = sum(map(seen, plays)), sum(d.duration_ms for d in drafts)
check("no draft was rejected", not any(b.rejected for b in batches))
check(
    "the time heard while the PC was on is right within 5 %",
    abs(log_ms - true_ms) < 0.05 * true_ms,  # short by what lies between two questions 3 min apart
    f"{true_ms / HOUR:.1f} h heard, {log_ms / HOUR:.1f} h in the log",
)
def heard_in(draft) -> int:
    """What was really heard between a logged play's start and its end."""
    lo, hi = ms(draft.started_at), ms(draft.ended_at)
    return sum(
        max(0, min(began + part, hi) - max(began, lo))
        for p in plays if p.begin < hi and p.end > lo for began, _, part in p.parts
    )


off = [d.duration_ms - heard_in(d) for d in drafts]
more, less = sum(n for n in off if n > 0), -sum(n for n in off if n < 0)
print(f"       {resumed} songs were picked up where they had been left")
print(f"       in the logged plays: {more / true_ms:.2%} too much, {less / true_ms:.2%} too little;"
      f" {sum(n > 20 * SECOND for n in off)} plays are over 20 s too long")
# What is left are ties no sampler can break: a jump in a pause long enough to have been played, a
# song picked up in its middle that nobody saw being left, music that stopped between two questions.
check("next to nothing is counted that was not heard", more < 0.005 * true_ms)
over = [d for d in drafts if d.duration_ms > ms(d.ended_at) - ms(d.started_at) + 1]
check("no play is longer than the time it took", not over, len(over) or "")
crossed = sum(ms(b.started_at) < ms(a.ended_at) - 1 for a, b in zip(drafts, drafts[1:], strict=False))
check("no two plays overlap", crossed == 0, crossed or "")
check("every key is its own", len({d.record_key for d in drafts}) == len(drafts))
long = [p for p in plays if seen(p) == p.heard >= 60 * SECOND]
missed = [
    p for p in long
    if not any(
        d.item_ref and p.item["uri"].endswith(d.item_ref.value)
        and ms(d.started_at) < p.end and ms(d.ended_at) > p.begin
        for d in drafts
    )
]
def was_asked(play: Play) -> bool:
    """A question fell into a moment at which it was playing."""
    return any(
        bisect_left(questions, began + part) > bisect_left(questions, began)
        for began, _, part in play.parts
    )


unexplained = [p for p in missed if was_asked(p)]
check("every play that ran when Spotify was asked has one", not unexplained, len(unexplained) or "")
print(f"       {len(missed)} of {len(long)} plays of a minute or more fell between two questions")
for p in unexplained[:5]:
    print("     ", p.item["uri"], [(c - START, a, b) for c, a, b in p.parts], p.end - START)

# ------------------------------------------------------------------- then the export of the month
with SessionLocal() as session:
    adapter = SimpleNamespace(
        key="spotify-poller",
        service="spotify",
        fetch=lambda cursor=None: iter(
            Batch(tuple(drafts[n : n + 40]), {"n": n}) for n in range(0, len(drafts), 40)
        ),
    )
    ingest(session, adapter)


def exported(play: Play) -> dict:
    kind = play.item["uri"].split(":")[1]
    end = datetime.fromtimestamp(play.end / 1000, UTC)
    row = {
        "ts": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ms_played": play.heard,
        "offline": False,
        "offline_timestamp": None,
        f"spotify_{kind}_uri": play.item["uri"],
    }
    if kind == "track":
        row["master_metadata_track_name"] = play.item["name"]
        row["master_metadata_album_artist_name"] = play.item["artists"][0]["name"]
        row["master_metadata_album_album_name"] = "Album"
    else:
        row["episode_name"], row["episode_show_name"] = play.item["name"], play.item["show"]["name"]
    return row


export = WORK / f"sampler-{SEED}" / "Streaming_History_Audio_2026_0.json"
export.parent.mkdir(exist_ok=True)
export.write_text(json.dumps([exported(p) for p in plays]), encoding="utf-8")
print("  export:", end=" ")
spotify_export.main([str(export)])

with sqlite3.connect(DB) as db:
    held = db.execute(
        "SELECT s.key, count(*), sum(e.duration_ms) FROM event e JOIN observation o"
        " ON o.event_id = e.id JOIN source s ON s.id = o.source_id GROUP BY s.key"
    ).fetchall()
by = {key: (n, total) for key, n, total in held}
true_total = sum(p.heard for p in plays)
check("every exported play is in the log once", by["spotify-export"][0] == len(plays))
check("the exported time adds up", by["spotify-export"][1] == true_total)
extra, extra_ms = by.get("spotify-poller", (0, 0))
with sqlite3.connect(DB) as db:
    left = db.execute(
        "SELECT o.record_key, o.duration_ms FROM observation o JOIN source s ON s.id = o.source_id"
        " WHERE s.key = 'spotify-poller'"
    ).fetchall()
by_key, causes, shown = {d.record_key: d for d in drafts}, {}, 0
for key, heard in left:
    draft = by_key[key]
    began, ended = ms(draft.started_at), ms(draft.ended_at)
    same = [
        p for p in plays
        if draft.item_ref and p.item["uri"].endswith(draft.item_ref.value)
        and p.begin < ended + SECOND and p.end > began - SECOND
    ]
    asleep = any(
        p.begin < edge < p.end + MINUTE for p in same for span in awake for edge in span
    )
    split = [d for d in drafts if d.item_ref == draft.item_ref and same
             and ms(d.started_at) < same[0].end and ms(d.ended_at) > same[0].begin]
    if asleep:
        cause = "the PC slept or woke during the play"
    elif len(split) > len(same):
        cause = "one play seen as two"
    elif same and abs(same[-1].end - ended) > 2 * MINUTE:
        cause = "ends too far apart"
    else:
        cause = "other"
    n, total = causes.get(cause, (0, 0))
    causes[cause] = n + 1, total + heard
    if cause != "the PC slept or woke during the play" and shown < 6:
        shown += 1
        print("     ", cause, "| log", began - START, ended - START, heard, "| true",
              [(p.begin - START, p.end - START, p.heard, p.parts[0][1], p.item["duration_ms"]) for p in same])
for cause, (n, total) in causes.items():
    print(f"      {n:3} plays, {total / HOUR:4.1f} h: {cause}")
print(
    f"  live plays the export did not match: {extra} of {len(drafts)}, {extra_ms / HOUR:.1f} h of"
    f" {true_total / HOUR:.1f} h, counted on top of the export ({extra_ms / true_total:.1%})"
)
print(f"\nseed {SEED}: {'all good' if not problems else f'{problems} check(s) failed'}")
sys.exit(1 if problems else 0)
