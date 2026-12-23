"""Songs looped offline, exported twice: is each play in the log once?

usage: python loops.py <api folder> <work folder> <seed>
Every loop is one song played 2 to 5 times offline: one ts, one ms_played, its own offline stamp each.
"""
import contextlib, io, json, os, random, shutil, sqlite3, subprocess, sys, uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

api, work, seed = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])
shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
os.environ["CONSTELLATE_OWNER_ID"] = str(uuid.UUID(int=1))
template, db = work / "template.db", work / "log.db"
env = {**os.environ, "CONSTELLATE_DATABASE_URL": f"sqlite:///{template.as_posix()}", "PYTHONPATH": str(api / "src")}
subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=api, env=env, check=True, capture_output=True)
os.environ["CONSTELLATE_DATABASE_URL"] = f"sqlite:///{db.as_posix()}"
from constellate.db import engine
from constellate.importers import spotify_export

def names(kind, n, rng):
    """Which rows have their URI, in the first export and in the second."""
    one = rng.randrange(n)
    if kind == "one gains": return [i != one for i in range(n)], [True] * n
    if kind == "one loses": return [True] * n, [i != one for i in range(n)]
    if kind == "none changes": same = [rng.random() < 0.7 for _ in range(n)]; return same, same
    if kind == "all gain": return [False] * n, [True] * n
    return [rng.random() < 0.5 for _ in range(n)], [rng.random() < 0.5 for _ in range(n)]

def run(kind, shuffled, count=int(os.environ.get("LOOPS", "800"))):
    rng = random.Random(f"{seed} {kind} {shuffled}")
    engine.dispose(); shutil.copy(template, db)
    exports, truth = ([], []), {}
    for w in range(count):
        n, ms = rng.randint(2, 5), rng.randint(120, 380) * 1000
        begun = datetime(2020, 1, 1, tzinfo=UTC) + timedelta(days=w)
        starts = [begun + i * timedelta(milliseconds=ms + 2000) for i in range(n)]
        ts = (starts[-1] + timedelta(hours=9)).strftime("%Y-%m-%dT%H:%M:%SZ")
        uri = f"spotify:track:{w:022d}"
        for s in starts: truth[s.replace(microsecond=0)] = w
        for export, named in zip(exports, names(kind, n, rng)):
            rows = [{"ts": ts, "ms_played": ms, "offline": True, "offline_timestamp": int(s.timestamp()), "spotify_track_uri": uri if has else None,
                "master_metadata_track_name": f"Song {w}" if has else None, "master_metadata_album_artist_name": "Artist" if has else None, "master_metadata_album_album_name": None}
                for s, has in zip(starts, named)]
            if shuffled: rng.shuffle(rows)
            export.extend(rows)
    said = []
    for n, rows in enumerate(exports):
        folder = work / f"export{n}"; shutil.rmtree(folder, ignore_errors=True); folder.mkdir()
        (folder / "Streaming_History_Audio_2026_0.json").write_text(json.dumps(rows))
        with contextlib.redirect_stdout(io.StringIO()) as out: spotify_export.main([str(folder)])
        said.append(out.getvalue().strip().splitlines()[-1][-90:])
    con = sqlite3.connect(db)
    seen = Counter(datetime.fromisoformat(x).replace(tzinfo=UTC, microsecond=0) for (x,) in con.execute("SELECT started_at FROM event"))
    con.close()
    double = {truth[s] for s, k in seen.items() if k > 1}; lost = {w for s, w in truth.items() if s not in seen}
    print(f"seed {seed} {kind:12} {'shuffled' if shuffled else 'in order':8} | loops with a play double {len(double):3}, with one lost {len(lost):3} of {count} | {said[1]}", flush=True)

for kind in ("one gains", "one loses", "none changes", "all gain", "at random"):
    for shuffled in (False, True): run(kind, shuffled)
