"""One song heard twice on a plane at 21:00 on 30 December, reported together when the phone was online again on 2 January."""
import os, json, contextlib, io, sys
from pathlib import Path
root = Path(".").resolve(); d = root / "files/offline"; d.mkdir(exist_ok=True)
row = lambda ms, stamp: {"ts": "2025-01-02T09:15:00Z", "ms_played": ms, "spotify_track_uri": "spotify:track:S9", "master_metadata_track_name": "On the plane", "master_metadata_album_artist_name": "Someone", "master_metadata_album_album_name": "Z", "platform": "android", "conn_country": "DE", "reason_start": "trackdone", "reason_end": "trackdone", "shuffle": False, "skipped": False, "offline": True, "offline_timestamp": stamp, "incognito_mode": False}
(d / "Streaming_History_Audio_2024-2025_3.json").write_text(json.dumps([row(200_000, 1735588800), row(180_000, 1735589010)]))
db = root / f"offline-{sys.argv[1]}.db"; db.unlink(missing_ok=True); os.environ["CONSTELLATE_DATABASE_URL"] = f"sqlite:///{db.as_posix()}"; os.chdir(root)
from sqlalchemy import text
from constellate.db import SessionLocal, engine
from constellate.models import Base
from constellate.importers import history
Base.metadata.create_all(engine)
out = io.StringIO()
with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()): history.main([str(d)])
with SessionLocal() as s: print(f"  reader of {sys.argv[1]}:", out.getvalue().strip().splitlines()[-1], [tuple(r) for r in s.execute(text("select started_at, played_ms from play order by 1"))])
