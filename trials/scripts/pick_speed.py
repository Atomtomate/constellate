"""Both histories into the list, and what the page then costs; run with the cut copy on the path."""
import os, sys, time, statistics as st
from pathlib import Path
db = Path("pick.db").resolve(); [Path(str(db) + x).unlink(missing_ok=True) for x in ("", "-wal", "-shm", "-journal")]
os.environ["CONSTELLATE_DATABASE_URL"] = f"sqlite:///{db.as_posix()}"
import tracemalloc
from constellate.db import SessionLocal, engine
from constellate.models import Base
from constellate.repos import candidates
from constellate.importers import history
Base.metadata.create_all(engine)
for path in ("hist/sp", "hist/yt"):
    a = time.perf_counter(); history.main([path]); print(f"  {path}: {time.perf_counter() - a:.1f} s")
with SessionLocal() as s:
    for name, kw in {"most played": dict(service="spotify", text=None, order="plays"), "best of 2018": dict(service="spotify", text=None, order="plays", year=2018), "longest": dict(service="spotify", text=None, order="time"), "last watched": dict(service="youtube", text=None, order="last"), "search in both": dict(service=None, text="number 4711", order="plays"), "page 200": dict(service="youtube", text=None, order="last", offset=10_000)}.items():
        t = []
        for _ in range(7):
            a = time.perf_counter(); rows = candidates.page(s, **{"limit": 50, "offset": 0, "year": None, **kw}); t.append((time.perf_counter() - a) * 1000)
        print(f"  {name}: {st.median(t):.0f} ms, {len(rows)} rows")
with SessionLocal() as s:
    from sqlalchemy import text as sql
    a = time.perf_counter(); rows = s.execute(sql("select creator, sum(plays) n, count(distinct value) from candidate where service='youtube' group by creator order by n desc limit 50")).all(); print(f"  by channel: {(time.perf_counter() - a) * 1000:.0f} ms, {len(rows)} rows")
    print("  rows:", s.execute(sql("select service, count(*) from candidate group by service")).all())
print(f"  database: {db.stat().st_size / 1e6:.1f} MB")
