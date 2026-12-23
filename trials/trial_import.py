"""Import invented exports that have the awkward shapes of real ones, and compare the log with what
was really played: once, the same file again, then a longer export written another way.

usage: trial_import.py <spotify-SEED | de | en> <api folder of the checkout to test> <work folder>

Everything here is invented. The list of plays is made first; the files are written from it the way
Spotify and Takeout write them, so the log can be held against the plays and not against the files.
"""

import json
import os
import random
import sqlite3
import subprocess
import sys
import time
import zipfile
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

COMPARE = Path(__file__).parent / "compare_export.py"
failures = 0


def check(label: str, good: bool, detail: object = "") -> None:
    global failures
    failures += not good
    print(f"  {'ok  ' if good else 'FAIL'} {label} {detail}")


def ident(rng: random.Random, n: int) -> str:
    return "".join(rng.choices("ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz0123456789", k=n))


class Log:
    """One throwaway database and the commands that fill it."""

    def __init__(self, api: Path, file: Path) -> None:
        self.api, self.file = api, file
        self.spent: list[tuple[str, float]] = []
        file.unlink(missing_ok=True)
        self.env = {
            **os.environ,
            "CONSTELLATE_DATABASE_URL": f"sqlite:///{file.as_posix()}",
            "CONSTELLATE_OWNER_ID": "00000000-0000-7000-8000-000000000001",
            "PYTHONIOENCODING": "utf-8",
        }
        self.python("-m", "alembic", "upgrade", "head")

    def python(self, *args: str) -> str:
        begun = time.monotonic()
        done = subprocess.run(
            [sys.executable, *args], cwd=self.api, env=self.env, capture_output=True, text=True,
            encoding="utf-8",
        )
        if done.returncode not in (0, 1):
            raise SystemExit(done.stdout + done.stderr)
        self.spent.append((args[1] if args[0] == "-m" else "compare", time.monotonic() - begun))
        return done.stdout + (done.stderr if done.returncode else "")

    def events(self) -> list[tuple[datetime, int | None, str | None]]:
        with sqlite3.connect(self.file) as db:
            rows = db.execute(
                "SELECT e.started_at, e.duration_ms, i.title FROM event e"
                " LEFT JOIN item i ON i.id = e.item_id"
            ).fetchall()
        return [(datetime.fromisoformat(s).replace(tzinfo=UTC), ms, t) for s, ms, t in rows]

    def compare(self, *files: Path) -> None:
        out = self.python(str(COMPARE), *map(str, files))
        print("\n".join("    " + row for row in out.splitlines() if row.strip()))
        check("the comparison finds nothing to look at", "Nothing needs a look." in out)


# ------------------------------------------------------------------------------------ Spotify


@dataclass
class Play:
    start: datetime
    ms: int
    uri: str
    title: str
    artist: str
    kind: str
    offline: bool = False
    reported: datetime | None = None  # when Spotify learned of the end, if not at the end
    named: tuple[str, str] = ("full", "full")  # in the first and in the second export
    twice: bool = False  # the export repeats the row
    video: bool = False


def spotify_plays(rng: random.Random, sessions: int) -> list[Play]:
    tracks = [
        (f"spotify:track:{ident(rng, 22)}", f"Song {n}", f"Artist {n % 90}", rng.randint(120, 380))
        for n in range(1200)
    ]
    episodes = [
        (f"spotify:episode:{ident(rng, 22)}", f"Episode {n}", f"Show {n % 9}", 2400)
        for n in range(80)
    ]
    plays: list[Play] = []
    now = datetime(2014, 1, 6, 7, 0, tzinfo=UTC)
    for _ in range(sessions):
        offline = rng.random() < 0.12
        first = len(plays)
        loop = rng.choice(tracks) if offline and rng.random() < 0.4 else None
        for n in range(rng.randint(3, 22)):
            episode = rng.random() < 0.03
            uri, title, by, length = (
                loop if loop and n < 3 else rng.choice(episodes if episode else tracks)
            )
            full = (loop and n < 3) or rng.random() < 0.6
            ms = length * 1000 if full else rng.randint(0, length * 1000)
            plays.append(
                Play(now, ms, uri, title, by, uri.split(":")[1], offline,
                     video=rng.random() < 0.01 and not offline)
            )
            now += timedelta(milliseconds=ms + rng.randint(200, 3000))
            if not offline and rng.random() < 0.03:
                # A click away and back: two more rows of the same track within one second.
                now = now.replace(microsecond=100_000)
                for click in (0, rng.randint(150, 700)):
                    plays.append(Play(now, click, uri, title, by, uri.split(":")[1]))
                now += timedelta(seconds=1)
        if offline:
            # The device reports the session later, in one or two goes, each under one ts.
            reported = now + timedelta(minutes=rng.choice([1, 40, 900, 5000]))
            half = rng.randint(first, len(plays))
            for n, play in enumerate(plays[first:], start=first):
                play.reported = reported if n < half else reported + timedelta(seconds=7)
        now += timedelta(minutes=rng.expovariate(1 / 500) + 3)
    for play in plays:
        roll = rng.random()
        if roll < 0.015:
            play.named = ("bare", "full")
        elif roll < 0.020:
            play.named = ("full", "bare")
        elif roll < 0.025:
            play.named = ("bare", "bare")
        elif roll < 0.028:
            play.named = ("uri only", "bare")
        play.twice = rng.random() < 0.008
    return plays


def spotify_row(play: Play, export: int, rng: random.Random) -> dict:
    end = play.start + timedelta(milliseconds=play.ms)
    ts = (play.reported or end).strftime("%Y-%m-%dT%H:%M:%SZ")
    start_ms = int(play.start.timestamp() * 1000)
    in_ms = export == 2 or play.start.year >= 2018
    stamp = start_ms if in_ms else start_ms // 1000
    if not play.offline:
        # The field is filled in for many plays that were not offline, and means nothing there.
        stamp = rng.choice([None, 0, stamp - 86_400])
    row = {
        "ts": ts,
        "platform": rng.choice(["android", "windows"]),
        "ms_played": play.ms,
        "conn_country": "PT",
        "ip_addr": f"203.0.113.{rng.randint(1, 254)}",
        "master_metadata_track_name": None,
        "master_metadata_album_artist_name": None,
        "master_metadata_album_album_name": None,
        "spotify_track_uri": None,
        "episode_name": None,
        "episode_show_name": None,
        "spotify_episode_uri": None,
        "reason_start": "clickrow",
        "reason_end": rng.choice(["trackdone", "fwdbtn"]),
        "shuffle": False,
        "skipped": False,
        "offline": play.offline,
        "offline_timestamp": stamp,
        "incognito_mode": False,
    }
    named = play.named[export - 1]
    if named != "bare":
        row[f"spotify_{play.kind}_uri"] = play.uri
    if named == "full" and play.kind == "track":
        row["master_metadata_track_name"] = play.title
        row["master_metadata_album_artist_name"] = play.artist
        row["master_metadata_album_album_name"] = "Album"
    elif named == "full":
        row["episode_name"], row["episode_show_name"] = play.title, play.artist
    if export == 2:
        row["a_field_spotify_added"] = None
    return row


def write_export(path: Path, plays: list[Play], export: int, per_file: int) -> None:
    rng = random.Random(7)  # the same row in both exports, but for what an export changes
    audio, video = [], []
    for play in plays:
        row = spotify_row(play, export, rng)
        (video if play.video else audio).extend([row, dict(row)] if play.twice else [row])
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        folder = "Spotify Extended Streaming History"
        for rows, kind in ((audio, "Audio"), (video, "Video")):
            rows.sort(key=lambda r: r["ts"])
            for n, lo in enumerate(range(0, len(rows), per_file)):
                name = f"{folder}/Streaming_History_{kind}_{rows[lo]['ts'][:4]}_{n}.json"
                archive.writestr(name, json.dumps(rows[lo : lo + per_file]))


def hold_plays(log: Log, plays: list[Play], given_as) -> None:
    """Compare the log with the plays: how many, how long, when, and under which name."""
    events = sorted(log.events(), key=lambda e: (e[1], e[0]))
    truth = sorted(plays, key=lambda p: (p.ms, p.start))
    check("every play is in the log once", len(events) == len(truth), (len(events), len(truth)))
    total = sum(p.ms for p in truth)
    check("the time played adds up", sum(e[1] for e in events) == total)
    if len(events) != len(truth):
        return
    # Rows are written to the second, so a start may be up to a second early.
    off = [abs((e[0] - p.start).total_seconds()) for e, p in zip(events, truth, strict=True)]
    check("every play starts when it was heard", max(off) <= 1.0, f"furthest {max(off):.3f} s")
    # A row with a URI and no title is named only if the log already knew the URI.
    may_be = {"full": lambda p: {p.title}, "bare": lambda p: {None}, "uri only": lambda p: {None, p.title}}
    wrong = sum(e[2] not in may_be[given_as(p)](p) for e, p in zip(events, truth, strict=True))
    check("every play has its own name, if the export gave one", wrong == 0, wrong or "")


def spotify(api: Path, work: Path, seed: int) -> None:
    plays = spotify_plays(random.Random(seed), 420)
    cut = len(plays) - len(plays) // 20
    first, second = work / f"my_spotify_data-{seed}.zip", work / f"my_spotify_data-{seed}b.zip"
    write_export(first, plays[:cut], 1, 1400)
    write_export(second, plays, 2, 1700)
    log = Log(api, work / f"spotify-{seed}.db")

    print(f"First export, {cut} plays")
    print("   ", log.python("-m", "constellate.importers.spotify_export", str(first)).strip())
    hold_plays(log, plays[:cut], lambda p: p.named[0])
    log.compare(first)
    print("The same export again")
    print("   ", log.python("-m", "constellate.importers.spotify_export", str(first)).strip())
    check("nothing is added", len(log.events()) == cut)
    print(f"A second export, {len(plays)} plays")
    print("   ", log.python("-m", "constellate.importers.spotify_export", str(second)).strip())
    new = {id(p) for p in plays[cut:]}
    hold_plays(log, plays, lambda p: p.named[id(p) in new])
    log.compare(first, second)
    print("seconds:", ", ".join(f"{name.split('.')[-1]} {s:.0f}" for name, s in log.spent))


# ------------------------------------------------------------------------------------ YouTube

WORDS = {
    "de": {
        "member": "Takeout/YouTube und YouTube Music/Verlauf/Wiedergabeverlauf.json",
        "watched": "{}\u00a0angesehen",
        "removed": None,
        "control": ["Web- & App-Aktivitäten", "YouTube-Wiedergabeverlauf"],
        "ad": "Von Google Anzeigen",
        "other": {"title": "Hat Anzeigen auf der YouTube-Startseite angesehen", "ad": True},
    },
    "en": {
        "member": "Takeout/YouTube and YouTube Music/history/watch-history.json",
        "watched": "Watched {}",
        "removed": "Watched a video that has been removed",
        "control": ["YouTube watch history"],
        "ad": "From Google Ads",
        "other": {"title": "Visited YouTube Music", "titleUrl": "https://music.youtube.com/"},
    },
}


def takeout_row(at: datetime, video: tuple, state: str, ad: bool, words: dict) -> dict:
    video_id, title, channel, music = video
    url = f"https://{'music' if music else 'www'}.youtube.com/watch?v={video_id}"
    row = {"header": "YouTube Music" if music else "YouTube"}
    if state == "removed":
        row["title"] = words["removed"]
    else:
        row["title"] = words["watched"].format(title if state == "there" else url)
        row["titleUrl"] = url
        if state == "there":
            row["subtitles"] = [
                {"name": channel, "url": f"https://www.youtube.com/channel/UC{channel[-1] * 22}"}
            ]
    row["time"] = at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{at.microsecond // 1000:03d}Z"
    row["products"] = ["YouTube"]
    row["activityControls"] = words["control"]
    if ad:
        row["details"] = [{"name": words["ad"]}]
    return row


def takeout(language: str, api: Path, work: Path) -> None:
    words, rng = WORDS[language], random.Random(2)
    videos = [
        (ident(rng, 11), f"Video {n} (Teil {n % 5})", f"Kanal {n % 40}", rng.random() < 0.15)
        for n in range(1500)
    ]
    gone = ["url"] if words["removed"] is None else ["url", "removed"]
    # What Takeout can still say of each video in the first and in the second file.
    states = {}
    for video in videos:
        roll = rng.random()
        was = "there" if roll < 0.93 else rng.choice(gone)
        stays = 0.94 if was == "there" else 0.5
        states[video] = (was, was if rng.random() < stays else rng.choice(["there", *gone]))
    # Once removed, a video does not come back under its address.
    states = {v: (a, a if a == "removed" else b) for v, (a, b) in states.items()}

    watches, now = [], datetime(2019, 3, 1, 8, 0, tzinfo=UTC)
    for _ in range(5000):
        now += timedelta(seconds=rng.expovariate(1 / 9000) + 1, milliseconds=rng.randint(0, 999))
        now = now.replace(microsecond=now.microsecond // 1000 * 1000)
        watches.append((now, rng.choice(videos), rng.random() < 0.35))
    cut = len(watches) - len(watches) // 20

    def write(path: Path, rows: list, export: int) -> None:
        out = [takeout_row(at, v, states[v][export - 1], ad, words) for at, v, ad in rows]
        for n in range(0, len(out), 900):
            extra = {k: v for k, v in words["other"].items() if k != "ad"}
            extra = {"header": "YouTube", **extra, "time": out[n]["time"],
                     "activityControls": words["control"]}
            if words["other"].get("ad"):
                extra["details"] = [{"name": words["ad"]}]
            out.append(extra)
        out.sort(key=lambda r: r["time"], reverse=True)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("Takeout/archive_browser.html", "<html></html>")
            archive.writestr(words["member"], json.dumps(out, ensure_ascii=False))

    def hold(rows: list, titled: dict) -> None:
        real = {at: v for at, v, ad in rows if not ad}
        events = {start: title for start, _, title in log.events()}
        check("every watch is in the log once, no ad is", len(log.events()) == len(real),
              (len(log.events()), len(real)))
        check("every watch is at its own time", set(events) == set(real))
        wrong = [at for at in real if events.get(at) != titled[at]]
        check("every watch has its video's name, if a file gave one", not wrong, len(wrong) or "")

    first, second = work / f"takeout-{language}-1.zip", work / f"takeout-{language}-2.zip"
    write(first, watches[:cut], 1)
    write(second, watches, 2)
    log = Log(api, work / f"{language}.db")

    titled = {at: v[1] if states[v][0] == "there" else None for at, v, ad in watches[:cut]}
    print(f"First Takeout, {cut} rows and a few that are no watch")
    print("   ", log.python("-m", "constellate.importers.youtube_takeout", str(first)).strip())
    hold(watches[:cut], titled)
    log.compare(first)
    print("The same Takeout again")
    print("   ", log.python("-m", "constellate.importers.youtube_takeout", str(first)).strip())
    check("nothing is added", len(log.events()) == sum(not ad for _, _, ad in watches[:cut]))

    # A new watch has its video's name if this file gives it or the log already knew it.
    known = {v for at, v, ad in watches[:cut] if not ad and states[v][0] == "there"}
    for at, v, ad in watches[cut:]:
        here = states[v][1]
        if here == "there" and not ad:
            known.add(v)
        titled[at] = v[1] if here == "there" or (here == "url" and v in known) else None
    print(f"A second Takeout, {len(watches)} rows")
    print("   ", log.python("-m", "constellate.importers.youtube_takeout", str(second)).strip())
    hold(watches, titled)
    log.compare(first, second)
    print("seconds:", ", ".join(f"{name.split('.')[-1]} {s:.0f}" for name, s in log.spent))


def main() -> int:
    part, api, work = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    work.mkdir(parents=True, exist_ok=True)
    kind, _, seed = part.partition("-")
    spotify(api, work, int(seed)) if kind == "spotify" else takeout(part, api, work)
    print(f"\n{part}: {'all good' if not failures else f'{failures} check(s) failed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
