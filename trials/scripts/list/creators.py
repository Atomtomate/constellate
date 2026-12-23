"""Artists and channels to choose from: what main already answers, on the same invented files; and whether the log finds umlauts any better."""
import os, contextlib, io
from pathlib import Path
root = Path(".").resolve(); db = root / "creators.db"; [Path(str(db) + x).unlink(missing_ok=True) for x in ("", "-wal", "-shm", "-journal")]
os.environ |= {"CONSTELLATE_DATABASE_URL": f"sqlite:///{db.as_posix()}", "CONSTELLATE_OWNER_ID": "01900000-0000-7000-8000-000000000001"}; os.chdir(root)
import datetime as dt
from sqlalchemy import select
from constellate.db import SessionLocal, engine
from constellate.models import Base, CreatorRef
from constellate.repos.events import EventFilter
from constellate.repos.totals import totals_by_creator
from constellate.importers import spotify_export as a, youtube_takeout as y
Base.metadata.create_all(engine)
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()): y.main([str(root / "files/september")]); y.main([str(root / "files/october")]); y.main([str(root / "files/second-account")]); a.main([str(root / "files/spotify")])
import inspect; print("  filter:", inspect.signature(EventFilter))
with SessionLocal() as s:
    for t in totals_by_creator(s, now=dt.datetime.now(dt.UTC), flt=EventFilter(tz="Europe/Berlin"), sort="plays", limit=50):
        print("  ", t.label, t.figures.event_count, s.scalars(select(CreatorRef.value).where(CreatorRef.creator_id == t.id)).all())
