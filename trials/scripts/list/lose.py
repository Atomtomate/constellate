"""The same imports into the cut's list and into the log that is on main: lose.py cut|base."""
import os, sys, contextlib, io, uuid
from pathlib import Path
mode = sys.argv[1]; root = Path(".").resolve(); F = root / "files"
db = root / f"lose-{mode}.db"; [Path(str(db) + x).unlink(missing_ok=True) for x in ("", "-wal", "-shm", "-journal")]
os.environ |= {"CONSTELLATE_DATABASE_URL": f"sqlite:///{db.as_posix()}", "CONSTELLATE_OWNER_ID": "01900000-0000-7000-8000-000000000001"}
os.chdir(root)
from sqlalchemy import text
from constellate.db import SessionLocal, engine
from constellate.models import Base
def fresh(): Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
def show():
    q = ("select service, title, sum(plays) from candidate group by namespace, value order by service, min(first_at)" if mode in ("cut","fixed")
         else "select e.service, coalesce(i.title,'(no item)'), count(*) from event e left join item i on i.id=e.item_id group by e.service, i.id order by e.service, min(e.started_at)")
    with SessionLocal() as s: rows = s.execute(text(q)).all()
    return {svc: [f"{t} x{n}" for sv, t, n in rows if sv == svc] for svc in ("spotify", "youtube")}
def imp(*what):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        if mode in ("cut", "fixed"):
            from constellate.importers import history
            code = history.main([str(F / what[0])])
        else:
            from constellate.importers import spotify_export, youtube_takeout
            code = (spotify_export if what[0].startswith("spotify") else youtube_takeout).main([str(F / what[0])])
    said = " | ".join(l for l in out.getvalue().splitlines() if not l.startswith("{") and "INFO" not in l and "WARNING" not in l)
    print(f"  import {what[0]}: exit {code}; {said[:230]}")
for title, steps in {
    "1. a video removed between two monthly files": ["september", "october"],
    "2. a second account's file": ["september", "second-account"],
    "3. a later file that no longer holds the old years": ["september", "only-recent"],
    "4. one YouTube .json after Spotify's folder": ["spotify", "september/watch-history.json"],
    "5. one .json of Spotify's two": ["spotify", "spotify/Streaming_History_Audio_2020_1.json"],
    "6. both monthly files in one folder": ["both-months"],
}.items():
    print(title); fresh()
    for step in steps: imp(step)
    for svc, rows in show().items(): print(f"    {svc}: {rows}")
