"""One real import in a second process while this one reads the newest plays and saves single entries."""
import glob, os, pathlib, subprocess, sys, threading, time
HERE = pathlib.Path(__file__).parent.resolve(); db = HERE / "work" / sys.argv[1]
for f in db.parent.glob(sys.argv[1] + "*"): f.unlink()
os.environ["CONSTELLATE_DATABASE_URL"] = "sqlite:///" + db.as_posix()
from sqlalchemy import func, select
from constellate.db import SessionLocal, engine
from constellate.domain.vocab import ItemKind
from constellate.models import Base, Event, Item, ItemRef
Base.metadata.create_all(engine)
a = time.time(); p = subprocess.Popen([sys.executable, "-m", "constellate.importers.spotify_export", *glob.glob(str(HERE.parent / "exp1/*.json"))], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=HERE / "work")
errors, waits = [], {"read": [], "save": []}
def loop(who, step):
    n = 0
    while p.poll() is None:
        n += 1; t = time.perf_counter()
        try:
            with SessionLocal() as s: step(s, n)
        except Exception as e: errors.append(f"{who}: {type(e).__name__} {e}"[:110])
        waits[who].append(time.perf_counter() - t); time.sleep(.1)
def save(s, n):
    it = Item(service="youtube", kind=ItemKind.VIDEO, title=f"Pick {n}", detail={}); s.add(it); s.flush(); s.add(ItemRef(item_id=it.id, namespace="youtube:video", value=f"p{n}")); s.commit()
ts = [threading.Thread(target=loop, args=x) for x in (("read", lambda s, n: s.execute(select(Event.started_at, Item.title).join(Item, Item.id == Event.item_id).order_by(Event.started_at.desc()).limit(50)).all()), ("save", save))]
[t.start() for t in ts]; [t.join() for t in ts]; out = p.stdout.read().strip().splitlines()[-1]
with engine.connect() as c: mode, ok = c.exec_driver_sql("pragma journal_mode").scalar(), c.exec_driver_sql("pragma integrity_check").scalar()
with SessionLocal() as s: print(f"{mode}: import {time.time() - a:.0f} s, {out[-20:]}; {len(errors)} errors {errors[:2]};", {k: f"{len(v)}x, longest {max(v):.1f} s" for k, v in waits.items()}, "plays", s.scalar(select(func.count(Event.id))), ok)
