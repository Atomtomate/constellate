"""A song looped offline, its rows cut across the files of an export: is each play in the log once?

usage: python split_loops.py <api folder> <work folder> <seed> [case ...]

Every loop is one song played n times offline: one ``ts``, one ``ms_played``, a stamp of its own each.
Which rows have their identifier, where each export cuts them in two and in what order they lie all vary.
Then the same with two whole exports in one folder, with files given singly, and with plays whose title
stands in another row. ``split-loops.patch`` is the form of the importer that was tried against it.
"""

import contextlib
import io
import itertools
import json
import os
import random
import shutil
import sqlite3
import subprocess
import sys
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

api, work, seed = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])
shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)
os.environ["CONSTELLATE_OWNER_ID"] = str(uuid.UUID(int=1))
template, db = work / "template.db", work / "log.db"
env = {**os.environ, "CONSTELLATE_DATABASE_URL": f"sqlite:///{template.as_posix()}", "PYTHONPATH": str(api / "src")}
subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=api, env=env, check=True, capture_output=True)
os.environ["CONSTELLATE_DATABASE_URL"] = f"sqlite:///{db.as_posix()}"

from constellate.db import engine  # noqa: E402
from constellate.importers import spotify_export  # noqa: E402

rng = random.Random(seed)
# n plays, which rows have their identifier in each export, and where each export is cut.
LOOPS = [
    (n, a, b, i, j)
    for n in (2, 3)
    for a in itertools.product((0, 1), repeat=n)
    for b in itertools.product((0, 1), repeat=n)
    for i in range(n + 1)
    for j in range(n + 1)
]
STAMPS = {
    "s": lambda start: int(start.timestamp()),
    "ms": lambda start: int(start.timestamp()) * 1000 + 437,
    "none": lambda start: None,
    "later": lambda start: int(start.timestamp()) + 1,
}


def rows_of(world, n, named, stamp):
    """The n rows of one loop as the export has them, and the ``ts`` they share."""
    begun = datetime(2020, 1, 1, tzinfo=UTC) + timedelta(days=world)
    starts = [begun + timedelta(seconds=203 * k) for k in range(n)]
    ts = (starts[-1] + timedelta(hours=9)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return [
        {
            "ts": ts,
            "ms_played": 200_000,
            "offline": True,
            "offline_timestamp": STAMPS[stamp](start),
            "spotify_track_uri": f"spotify:track:{world:022d}" if has else None,
            "master_metadata_track_name": f"Song {world}" if has else None,
            "master_metadata_album_artist_name": "Artist" if has else None,
            "master_metadata_album_album_name": None,
        }
        for start, has in zip(starts, named)
    ], ts


def give(*exports):
    """Import a folder holding these exports, each a tuple of files, in a folder of its own."""
    top = work / "given"
    shutil.rmtree(top, ignore_errors=True)
    for e, files in enumerate(exports):
        (top / f"export{e}").mkdir(parents=True)
        for k, rows in enumerate(files):
            if rows is not None:
                (top / f"export{e}" / f"Streaming_History_Audio_2020_{k}.json").write_text(json.dumps(rows))
    with contextlib.redirect_stdout(io.StringIO()):
        spotify_export.main([str(top)])


def fresh():
    engine.dispose()
    shutil.copy(template, db)


def off(want):
    """How many of the wanted moments have a play too many, and how many one too few."""
    con = sqlite3.connect(db)
    seen = Counter(k.rpartition("@")[2].partition("/")[0] for (k,) in con.execute("SELECT record_key FROM observation"))
    con.close()
    return sum(seen[t] > n for t, n in want.items()), sum(seen[t] < n for t, n in want.items())


def exports_of(worlds, stamp, *, renamed=True, shuffled=False, singles=0):
    """Two exports of these loops, each cut in two files; ``singles`` adds single plays, half online."""
    first, second, want = ([], []), ([], []), {}
    alone = [(1, (1,), (1,), k % 2, k % 2) for k in range(singles)]
    for w, (n, a, b, i, j) in enumerate([*alone, *worlds]):
        for e, (files, named, cut, st) in enumerate(((first, a, i, "s"), (second, b if renamed else a, j, stamp))):
            rows, ts = rows_of(w, n, named, st)
            for row in rows:
                if w < singles // 2:
                    row.update(offline=False, offline_timestamp=None)
                if e:
                    row["audiobook_title"] = None  # the newer export has a field more
            if shuffled and rng.random() < 0.4:
                rng.shuffle(rows)
            files[0].extend(rows[:cut])
            files[1].extend(rows[cut:])
        want[ts] = n
    return first, second, want


def say(case, count, text):
    print(f"{case:22} {count:5} moments | double, lost: {text}", flush=True)


def two_exports(case, worlds, stamp, renamed=True):
    first, second, want = exports_of(worlds, stamp, renamed=renamed, shuffled=True)
    fresh()
    give(first)
    one = off(want)
    give(second)
    two = off(want)
    give(first)
    say(case, len(want), f"first export {one}, second {two}, the first again {off(want)}")


def one_folder(case, stamp):
    first, second, want = exports_of(rng.sample(LOOPS, 300), stamp, singles=600)
    fresh()
    give(first, second)
    say(case, len(want), f"both exports in one folder {off(want)}")


def interrupted(case):
    first, second, want = exports_of(rng.sample(LOOPS, 500), "s")
    fresh()
    give((first[0], None))
    give(first)
    one = off(want)
    give(second)
    say(case, len(want), f"broken off after one file, then whole {one}, second export {off(want)}")


def singly(case):
    first, second, want = exports_of(rng.sample(LOOPS, 500), "s", renamed=False)
    fresh()
    give((first[0], None))
    give((None, first[1]))
    one = off(want)
    give(second)
    say(case, len(want), f"each file on its own {one}, second export {off(want)}")


def titles(case):
    """One song played three times; which plays have its title, and which file each is in, vary."""
    files, owed = ([], []), 0
    for w, (titled, cut) in enumerate(itertools.product(itertools.product((0, 1), repeat=3), range(4))):
        for k, has in enumerate(titled):
            at = datetime(2021, 1, 1, 9, tzinfo=UTC) + timedelta(days=w, hours=k)
            files[k >= cut].append(
                {
                    "ts": at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "ms_played": 180_000,
                    "offline": False,
                    "offline_timestamp": None,
                    "spotify_track_uri": f"spotify:track:{w:022d}",
                    "master_metadata_track_name": f"Song {w}" if has else None,
                    "master_metadata_album_artist_name": "Artist" if has else None,
                    "master_metadata_album_album_name": None,
                }
            )
            owed += any(titled)
    fresh()
    give(files)
    con = sqlite3.connect(db)
    plays, named = con.execute("SELECT count(*), count(item_id) FROM event").fetchone()
    con.close()
    print(f"{case:22} {plays:5} plays, {owed} of a song that some row names, {named} have their item")


CASES = {
    "as sent": lambda c: two_exports(c, LOOPS, "s"),
    "stamps now in ms": lambda c: two_exports(c, rng.sample(LOOPS, 500), "ms"),
    "stamps vanish": lambda c: two_exports(c, rng.sample(LOOPS, 500), "none", renamed=False),
    "stamps move 1 s": lambda c: two_exports(c, rng.sample(LOOPS, 500), "later", renamed=False),
    "broken off": interrupted,
    "singly": singly,
    "together": lambda c: one_folder(c, "s"),
    "together, ms": lambda c: one_folder(c, "ms"),
    "together, no stamps": lambda c: one_folder(c, "none"),
    "together, 1 s": lambda c: one_folder(c, "later"),
    "titles": titles,
}
for case in sys.argv[4:] or CASES:
    CASES[case](case)
