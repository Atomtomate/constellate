"""The same store with the two WAL settings left out, and a killed writer checked properly in both modes."""
import os, pathlib, random, shutil, sqlite3, subprocess, sys, threading, time
HERE = pathlib.Path(__file__).parent.resolve(); WORK = HERE / "work"
os.environ["CONSTELLATE_DATABASE_URL"] = "sqlite://"
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session
from constellate.domain.vocab import ItemKind
from constellate.models import Base, Item, ItemRef
from constellate.models.note import Note
for f in WORK.glob("j_*"): f.unlink()
BODY = "Warum mir das gefallen hat und was ich daran mag. " * 8
def plain(p):
    x = create_engine("sqlite:///" + p.as_posix(), hide_parameters=True)
    @event.listens_for(x, "connect")
    def up(c, _): c.execute("PRAGMA foreign_keys=ON"); c.execute("PRAGMA busy_timeout=30000")
    Base.metadata.create_all(x); return x
def add(engine, n):
    with Session(engine) as s:
        it = Item(service="youtube", kind=ItemKind.VIDEO, title=f"Video {n}", detail={}); s.add(it); s.flush()
        s.add(ItemRef(item_id=it.id, namespace="youtube:video", value=f"v{n}")); s.add(Note(item_id=it.id, body=BODY, rating=3)); s.commit()
def look(path, sql="select count(*) from note"):
    try: c = sqlite3.connect(path); n = c.execute(sql).fetchone()[0]; ok = c.execute("pragma integrity_check").fetchone()[0]; c.close(); return n, ok[:60]
    except sqlite3.Error as e: return -1, f"{type(e).__name__}: {e}"[:80]
db = WORK / "j_a.db"; x = plain(db); short = 0
for n in range(1, 151):
    add(x, n); shutil.copyfile(db, WORK / "j_copy.db"); short += look(WORK / "j_copy.db") != (n, "ok")
print("A no WAL: copies of the one file after each of 150 saved entries that lacked something:", short, "| files beside it:", [f.name for f in WORK.glob("j_a.db*")])
errors, waits, end = [], {"pc": [], "phone": [], "read": [], "backup": []}, time.time() + 8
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
    c = sqlite3.connect(db, timeout=30); c.execute("VACUUM INTO ?", (str(WORK / f"j_b{n}.db"),)); c.close(); assert look(WORK / f"j_b{n}.db")[1] == "ok"
torn = [0, 0]
def raw(n): shutil.copyfile(db, WORK / "j_torn.db"); torn[0] += 1; torn[1] += look(WORK / "j_torn.db")[1] != "ok"
waits["copy"] = []
ts = [threading.Thread(target=run, args=a) for a in (("pc", lambda n: add(x, 1000 + n), .03), ("phone", lambda n: add(x, 10**6 + n), .03), ("read", read, .03), ("backup", back, 1), ("copy", raw, .01))]
[t.start() for t in ts]; [t.join() for t in ts]
print(f"B no WAL: PC, phone, reader, backup and a copying program at once: {len(errors)} errors {errors[:3]};", {k: f"{len(v)}x, longest {max(v):.0f} ms" for k, v in waits.items()}, look(db), f"| plain copies damaged: {torn[1]} of {torn[0]}")
W = "import sqlite3, sys\nc = sqlite3.connect(sys.argv[1], timeout=30)\nfor p in sys.argv[3].split(chr(44)): c.execute(\"PRAGMA \" + p)\nn = int(sys.argv[2])\nwhile True:\n    n += 1; c.execute(\"insert into t values (?, ?)\", (n, \"x\" * 2000)); c.execute(\"update k set n = ?\", (n,)); c.commit(); print(n, flush=True)\n"
for name, pragmas in (("WAL/NORMAL, as the patch", "journal_mode=WAL,synchronous=NORMAL"), ("no WAL, defaults", "synchronous=FULL")):
    p = WORK / ("j_k" + name[:2].strip() + ".db"); c = sqlite3.connect(p); c.execute("create table t (n integer primary key, x text)"); c.execute("create table k (n int)"); c.execute("insert into k values (0)"); c.commit(); c.close()
    last, lost, split, bad, first_errors, waited = 0, 0, 0, 0, [], 0.0
    for _ in range(14):
        proc = subprocess.Popen([sys.executable, "-I", "-c", W, str(p), str(last), pragmas], stdout=subprocess.PIPE, text=True); until = last + random.randint(5, 700); seen = last
        for line in proc.stdout:
            seen = int(line)
            if seen >= until: proc.kill(); break
        for line in proc.stdout:
            if line.strip().isdigit() and line.endswith("\n"): seen = int(line)
        proc.wait(); a = time.perf_counter(); got = look(p, "select max(n) from t")
        if got[0] == -1:
            first_errors.append(got[1])
            while got[0] == -1 and time.perf_counter() - a < 5: time.sleep(.05); got = look(p, "select max(n) from t")
            waited = max(waited, time.perf_counter() - a)
        lost += max(0, seen - got[0]); bad += got[1] != "ok"; split += look(p, "select n from k")[0] != got[0]; last = got[0]
    print(f"C {name}: 14 kills, {last} entries; acknowledged but gone {lost}, half-written {split}, damaged {bad}; first look after the kill failed {len(first_errors)}x {first_errors[:1]}, well again after {waited:.2f} s at most")
