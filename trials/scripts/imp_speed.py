"""How long the log's own importers take for a piece of a history, on one SQLite file."""
import os, sys, time
from pathlib import Path
db = Path("imp2.db").resolve(); [Path(str(db) + x).unlink(missing_ok=True) for x in ("", "-wal", "-shm", "-journal")]
os.environ["CONSTELLATE_DATABASE_URL"] = f"sqlite:///{db.as_posix()}"
import logging; logging.disable(logging.CRITICAL)
from constellate.db import SessionLocal, engine
from constellate.models import Base
Base.metadata.create_all(engine)
from constellate.importers import spotify_export, youtube_takeout
for name, mod, path, n in (("spotify", spotify_export, "hist/s1", 6000), ("youtube", youtube_takeout, "hist/y1", 4000)):
    a = time.perf_counter()
    try: code = mod.main([path])
    except TypeError: sys.argv = ["x", path]; code = mod.main()
    t = time.perf_counter() - a; print(f"{name}: {n} records in {t:.1f} s, exit {code}, {t / n * 1000:.2f} ms each")
print(f"{db.stat().st_size / 1e6:.1f} MB")
