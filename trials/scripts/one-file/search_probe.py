"""Search, order and paging of a hand-picked collection on the patched store; then values that must survive."""
import datetime as dt, os, pathlib, random, sqlite3, time, uuid
from zoneinfo import ZoneInfo
HERE = pathlib.Path(__file__).parent.resolve(); WORK = HERE / "work"
os.environ.update(CONSTELLATE_DATABASE_URL="sqlite://", CONSTELLATE_OWNER_ID="00000000-0000-0000-0000-000000000001", CONSTELLATE_YOUTUBE_API_KEY="")
from sqlalchemy import and_, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from constellate.db import open_database
from constellate.domain.vocab import ItemKind
from constellate.models import Base, Item, ItemRef
from constellate.models.note import Note
for f in WORK.glob("s_*"): f.unlink()
e = open_database("sqlite:///" + (WORK / "s_a.db").as_posix()); Base.metadata.create_all(e)
item = lambda t, **k: Item(service="youtube", kind=ItemKind.VIDEO, title=t, detail=k)
with Session(e) as s:
    s.add_all([item(t) for t in ("Die Ärzte - Westerland", "BJÖRK live", "zebra", "Apfel", "Äpfel", "Klavierkonzert Nr. 2")]); s.commit()
    for w in ("ärzte", "björk", "KONZERT"): print(f"1 search {w!r} with SQLAlchemy ilike:", list(s.scalars(select(Item.title).where(Item.title.ilike(f"%{w}%")))))
    print("2 order by title:", list(s.scalars(select(Item.title).order_by(Item.title))))
    seen, cur = [], None
    names = {i.id: i.title for i in s.scalars(select(Item))}
    for _ in range(6):
        st = select(Item).order_by(Item.created_at.desc(), Item.id.desc()).limit(2)
        if cur: st = st.where(or_(Item.created_at < cur[0], and_(Item.created_at == cur[0], Item.id < cur[1])))
        page = list(s.scalars(st))
        if not page: break
        seen.append([names[i.id][:9] for i in page]); cur = (page[-1].created_at, page[-1].id)
    print("3 newest added first, two a page, six entries in all:", seen)
    one = s.scalars(select(Item)).first(); print("  look an entry up by its own created_at:", s.scalar(select(Item.title).where(Item.id == one.id, Item.created_at == one.created_at)), "| stored:", s.execute(text("select created_at from item limit 1")).scalar())
words = "Lied Stimme Gitarre Erinnerung Sommer Berlin Konzert Klavier Aufnahme ruhig laut traurig Text Bühne Größe".split(); r = random.Random(1)
with Session(e) as s:
    for n in range(5000):
        it = item(f"Eintrag {n}"); s.add(it); s.flush(); s.add(Note(item_id=it.id, body=" ".join(r.choices(words, k=150)) + (" Die Ärzte" if n % 500 == 0 else ""), rating=3))
    s.commit()
c = sqlite3.connect(WORK / "s_a.db"); c.create_function("fold", 1, lambda v: v.casefold() if v else v, deterministic=True)
def t(name, sql, *p): a = time.perf_counter(); n = len(c.execute(sql, p).fetchall()); print(f"  {name}: {n} hits, {(time.perf_counter() - a) * 1000:.0f} ms")
print("4 five thousand notes of about", c.execute("select avg(length(body)) from note").fetchone()[0], "characters")
t("plain LIKE ärzte", "select id from note where body like ?", "%ärzte%"); t("LIKE over a Python casefold", "select id from note where fold(body) like ?", "%ärzte%")
c.execute("""create virtual table note_fts using fts5(body, tokenize = "unicode61 remove_diacritics 2")"""); c.execute("insert into note_fts(rowid, body) select rowid, body from note")
c.execute("""create virtual table title_tri using fts5(title, tokenize = "trigram")"""); c.execute("insert into title_tri(rowid, title) select rowid, title from item")
t("full text arzte", "select rowid from note_fts where note_fts match ? order by rank", "arzte"); t("trigram konzert in titles", "select rowid from title_tri where title_tri match ?", "konzert"); c.commit()
bad = 0; berlin = ZoneInfo("Europe/Berlin"); zone = dt.UTC
probes = [dt.datetime(*v, tzinfo=zone) for v in ((1969, 12, 31, 23, 30), (1900, 1, 1), (2026, 3, 29, 0, 30), (2026, 3, 29, 1, 30), (2026, 10, 24, 22, 30), (2026, 10, 25, 1, 30), (2999, 12, 31, 23, 30))] + [dt.datetime(1960, 1, 1, tzinfo=zone) + dt.timedelta(seconds=r.randint(0, 2_500_000_000)) for _ in range(3000)]
with e.connect() as k:
    for v in probes: bad += k.exec_driver_sql("select date(timezone(?, ?))", ("Europe/Berlin", v.strftime("%Y-%m-%d %H:%M:%S.%f"))).scalar() != v.astimezone(berlin).date().isoformat()
print("5 local day against Python over", len(probes), "instants, 1900 to 2999, both clock changes:", bad, "wrong")
with Session(e) as s:
    d = {"a": "Ä\u0000😀", "n": None, "big": 2**60, "f": 0.1}; it = item("x" * 9000, **d); s.add(it); s.commit(); got = s.get(Item, it.id, populate_existing=True); print("6 JSON, UUID and enum come back equal:", got.detail == d, isinstance(got.id, uuid.UUID), got.kind is ItemKind.VIDEO, "| a title of 9,000 characters is accepted:", len(got.title))
    s.add(ItemRef(item_id=uuid.uuid4(), namespace="n", value="v"))
    try: s.commit(); print("  a ref to no item was ACCEPTED")
    except IntegrityError as err: s.rollback(); print("  a ref to no item is refused:", err.orig)
