"""If the collection sits on the tables the log fills: what a later import does to an artist the owner picked and wrote about."""
import os, sys, json, uuid, tempfile, logging
from pathlib import Path
from sqlalchemy import ForeignKey, String, select, text
from sqlalchemy.orm import Mapped, mapped_column
db = Path("trap.db").resolve(); [Path(str(db) + x).unlink(missing_ok=True) for x in ("", "-wal", "-shm", "-journal")]
os.environ["CONSTELLATE_DATABASE_URL"] = f"sqlite:///{db.as_posix()}"; os.environ["CONSTELLATE_OWNER_ID"] = str(uuid.uuid4()); mode = sys.argv[1]
from constellate.db import SessionLocal, engine
from constellate.models import Base, Creator
from constellate.models.base import Owned
from sqlalchemy import event as ev
ev.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
class Entry(Owned, Base):
    __tablename__ = "entry"
    creator_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("creator.id", ondelete=mode)); words: Mapped[str] = mapped_column(String)
Base.metadata.create_all(engine)
from constellate.importers import spotify_export
def row(ts, artist): return dict(ts=ts, ms_played=200000, master_metadata_track_name="Song", master_metadata_album_artist_name=artist, master_metadata_album_album_name="Album", spotify_track_uri="spotify:track:" + "a" * 22, platform="x", conn_country="DE", reason_start="a", reason_end="b", offline=False)
def run(name, rows):
    d = Path(tempfile.mkdtemp()); (d / f"Streaming_History_Audio_{name}.json").write_text(json.dumps(rows)); return spotify_export.main([str(d)])
logging.disable(logging.CRITICAL)
print("first import: exit", run("2026_1", [row("2026-01-01T10:00:00Z", "Old Name")]))
with SessionLocal() as s:
    s.add(Entry(creator_id=s.scalar(select(Creator.id).where(Creator.name == "Old Name")), words="my review")); s.commit()
print("the artist is renamed on Spotify; next year's export: exit", run("2026_1", [row("2026-01-01T10:00:00Z", "New Name"), row("2026-06-01T10:00:00Z", "New Name")]))
with SessionLocal() as s:
    print("  artists:", s.scalars(select(Creator.name)).all(), "| entries left:", s.scalars(select(Entry.words)).all(), "| plays:", s.scalar(text("select count(*) from event")))
