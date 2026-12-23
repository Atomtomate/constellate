"""The list's own query: umlauts, whose title it shows, and the SQL Postgres would get."""
import os, datetime as dt
from pathlib import Path
db = Path("engines.db").resolve(); [Path(str(db) + x).unlink(missing_ok=True) for x in ("", "-wal", "-shm", "-journal")]
os.environ["CONSTELLATE_DATABASE_URL"] = f"sqlite:///{db.as_posix()}"; os.chdir(db.parent)
import sqlite3
from sqlalchemy.dialects import postgresql
from constellate.db import SessionLocal, engine
from constellate.models import Base
from constellate.repos import candidates
Base.metadata.create_all(engine)
def row(value, title, creator, year, n=1): t = dt.datetime(year, 5, 1, tzinfo=dt.UTC); return dict(namespace="spotify:track", value=value, year=year, service="spotify", kind="track", title=title, creator=creator, plays=n, played_ms=1000, first_at=t, last_at=t)
args = dict(service=None, year=None, order="plays", limit=50, offset=0)
with SessionLocal() as s:
    candidates.replace(s, "spotify", [row("1", "Schrei nach Liebe", "Die Ärzte", 2017), row("2", "Jóga", "Björk", 2018), row("3", "ÜBER SIEBEN BRÜCKEN", "Karat", 2019)]); s.commit()
    for typed in ("Ärzte", "ärzte", "björk", "BJÖRK", "über", "brücken", "joga"):
        print(f"  search {typed!r}: {[r['creator'] for r in candidates.page(s, text=typed, **args)]}")
    print("SQLite", sqlite3.sqlite_version)
    for label, years in {"years in order": (2017, 2020, 2026), "a later file names an earlier year last": (2020, 2026, 2017)}.items():
        candidates.replace(s, "spotify", [row("9", f"title of {y}", "X", y) for y in years]); s.commit()
        print(f"  {label}: all {[r['title'] for r in candidates.page(s, text=None, **args)]}, one service {[r['title'] for r in candidates.page(s, text=None, **{**args, 'service': 'spotify'})]}")
    class Spy:
        def execute(self, q): self.q = q; return self
        def mappings(self): return []
    spy = Spy(); candidates.page(spy, text="x", **args)
    print(str(spy.q.compile(dialect=postgresql.dialect())))
    print("primary key:", [c.name for c in Base.metadata.tables["candidate"].primary_key])
