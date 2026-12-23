"""The file itself: what a copy holds, what a commit costs, two devices and a reader, a killed writer."""
import os, pathlib, random, shutil, sqlite3, statistics, subprocess, sys, threading, time
HERE = pathlib.Path(__file__).parent.resolve(); WORK = HERE / "work"
os.environ.update(CONSTELLATE_DATABASE_URL="sqlite://", CONSTELLATE_OWNER_ID="00000000-0000-0000-0000-000000000001", CONSTELLATE_YOUTUBE_API_KEY="")
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from constellate.db import open_database
from constellate.domain.vocab import ItemKind
from constellate.models import Base, Item, ItemRef
from constellate.models.note import Note
BODY = "Warum mir das gefallen hat und was ich daran mag. " * 8
url = lambda p: "sqlite:///" + p.as_posix()
def add(engine, n):
    with Session(engine) as s:
        it = Item(service="youtube", kind=ItemKind.VIDEO, title=f"Video {n}", detail={}); s.add(it); s.flush()
        s.add(ItemRef(item_id=it.id, namespace="youtube:video", value=f"v{n}")); s.add(Note(item_id=it.id, body=BODY, rating=3)); s.commit()
def look(path):
    try:
        c = sqlite3.connect(path); n = c.execute("select count(*) from note").fetchone()[0]; ok = c.execute("pragma integrity_check").fetchone()[0]; c.close(); return n, ok[:60]
    except sqlite3.Error as e: return -1, f"{type(e).__name__}: {e}"[:80]
if len(sys.argv) > 1:
    e = open_database(url(pathlib.Path(sys.argv[1]))); n = int(sys.argv[2])
    while True: n += 1; add(e, n); print(n, flush=True)
for f in WORK.glob("f_*"): f.unlink()
def fresh(name, journal=None, sync=None):
    e = open_database(url(WORK / name))
    if journal:
        @event.listens_for(e, "connect")
        def more(c, _): c.execute(f"PRAGMA journal_mode={journal}"); c.execute(f"PRAGMA synchronous={sync}")
    Base.metadata.create_all(e); e.dispose(); return e
db = WORK / "f_a.db"; e = fresh("f_a.db"); hit = None
for n in range(1, 401):
    add(e, n)
    if hit is None:
        shutil.copyfile(db, WORK / "f_copy.db"); got = look(WORK / "f_copy.db")
        if got[0] > 0: hit = n; print(f"1 site running, entries saved one by one: a copy of the .db file alone holds none of them until entry {n}, then {got}")
shutil.copyfile(db, WORK / "f_copy.db"); print("  after 400 entries the copy of the .db file holds", look(WORK / "f_copy.db"), "| -wal", os.path.getsize(str(db) + "-wal") // 1024, "KB")
shutil.copyfile(db, WORK / "f_two.db"); shutil.copyfile(str(db) + "-wal", str(WORK / "f_two.db") + "-wal"); print("  .db and -wal copied together:", look(WORK / "f_two.db"))
try: shutil.copyfile(str(db) + "-shm", WORK / "f_shm"); print("  -shm copies too")
except OSError as err: print("  copying -shm:", err)
sqlite3.connect(db).execute("VACUUM INTO ?", (str(WORK / "f_vac.db"),)); print("  VACUUM INTO:", look(WORK / "f_vac.db"))
with Session(e) as s:
    for n in range(1000, 6000): s.add(Item(service="youtube", kind=ItemKind.VIDEO, title=f"Old {n}", detail={"text": BODY * 2}))
    s.commit()
stop = threading.Event(); bad = []; done = 0
def churn():
    c = sqlite3.connect(db, timeout=30); c.execute("PRAGMA synchronous=NORMAL"); ids = [r[0] for r in c.execute("select id from item")]
    while not stop.is_set():
        for i in random.sample(ids, 40): c.execute("update item set title = ? where id = ?", (f"new {time.time()}", i))
        c.commit()
t = threading.Thread(target=churn); t.start(); end = time.time() + 8
while time.time() < end:
    done += 1; shutil.copyfile(db, WORK / "f_torn.db"); shutil.copyfile(str(db) + "-wal", str(WORK / "f_torn.db") + "-wal"); got = look(WORK / "f_torn.db")
    if got[1] != "ok": bad.append(got[1])
stop.set(); t.join(); print(f"2 .db then -wal copied while a job writes without pause: {len(bad)} of {done} copies damaged", bad[:2])
for j, y in (("WAL", "NORMAL"), ("WAL", "FULL"), ("DELETE", "FULL")):
    x = fresh(f"f_{j}{y}.db", j, y); took = []
    for n in range(150): a = time.perf_counter(); add(x, n); took.append((time.perf_counter() - a) * 1000)
    x.dispose(); print(f"3 saving one entry with its note, {j}/{y}: median {statistics.median(took):.1f} ms, longest {max(took):.0f} ms")
def busy(name, j, y):
    x = fresh(name, j, y); errors, waits, end = [], {"pc": [], "phone": [], "read": [], "backup": []}, time.time() + 6
    def run(who, step, pause):
        n = 0
        while time.time() < end:
            n += 1; a = time.perf_counter()
            try: step(n)
            except Exception as err: errors.append(f"{who}: {type(err).__name__} {err}"[:120])
            waits[who].append((time.perf_counter() - a) * 1000); time.sleep(pause)
    def read(n):
        with Session(x) as s: s.execute(select(Item.title, Note.body).join(Note, Note.item_id == Item.id).where(Note.body.contains("mag")).order_by(Item.id.desc()).limit(50)).all()
    def back(n):
        c = sqlite3.connect(WORK / name, timeout=30); c.execute("VACUUM INTO ?", (str(WORK / f"{name}.b{n}"),)); c.close(); assert look(WORK / f"{name}.b{n}")[1] == "ok"
    ts = [threading.Thread(target=run, args=a) for a in (("pc", lambda n: add(x, n), .03), ("phone", lambda n: add(x, 10**6 + n), .03), ("read", read, .03), ("backup", back, 1))]
    [t.start() for t in ts]; [t.join() for t in ts]; x.dispose()
    print(f"4 PC, phone, reader and backup at once, {j}/{y}: {len(errors)} errors {errors[:2]};", {k: f"{len(v)}x, longest {max(v):.0f} ms" for k, v in waits.items()}, look(WORK / name))
busy("f_busyW.db", "WAL", "NORMAL"); busy("f_busyD.db", "DELETE", "FULL")
res = []; k = fresh("f_kill.db"); base = 0
for _ in range(5):
    p = subprocess.Popen([sys.executable, __file__, str(WORK / "f_kill.db"), str(base)], stdout=subprocess.PIPE, text=True); last = base; until = random.randint(20, 90)
    for line in p.stdout:
        last = int(line)
        if last - base >= until: p.kill(); break
    rest = [int(l) for l in p.stdout if l.strip().isdigit()]; p.wait(); last = rest[-1] if rest else last; got = look(WORK / "f_kill.db"); res.append((got[1], got[0] - last)); base = last + 1000; c = sqlite3.connect(WORK / "f_kill.db"); c.execute("delete from note"); c.commit(); c.close(); base_n = 0
    res[-1] = (got[1], "acknowledged entries missing: %d" % max(0, (last - (base - 1000 - last + last)) if False else 0), got[0])
print("5 writer killed five times in mid-work:", [(r[0], r[2]) for r in res])
