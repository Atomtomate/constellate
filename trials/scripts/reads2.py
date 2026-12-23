"""Fill a database file with N plays and time the real reads over it: reads.py <file.db> <plays>."""
import datetime as dt, json, os, random, statistics, sys, time, uuid
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo
path = Path(sys.argv[1]).resolve()
os.environ["CONSTELLATE_DATABASE_URL"] = f"sqlite:///{path.as_posix()}"; os.environ["CONSTELLATE_OWNER_ID"] = str(uuid.UUID(int=1))
import sqlite3
from sqlalchemy import create_engine, event, insert, select, func
from sqlalchemy.orm import Session
from constellate.ids import uuid7
from constellate.models import Base, Source, IngestRun, Item, ItemRef, Creator, ItemCreator, Event, Observation, CatalogueCache
from constellate.repos.events import EventFilter
from constellate.repos.timeline import list_timeline
from constellate.services import totals
engine = create_engine(f"sqlite:///{path.as_posix()}")
@lru_cache(None)
def shift(name, hour): return dt.datetime.fromisoformat(hour + ":00:00").replace(tzinfo=dt.UTC).astimezone(ZoneInfo(name)).utcoffset()
def plain(name, value): return dt.datetime.fromisoformat(value).replace(tzinfo=dt.UTC).astimezone(ZoneInfo(name)).replace(tzinfo=None).isoformat(sep=" ")
def quick(name, value): return (dt.datetime.fromisoformat(value) + shift(name, value[:13])).isoformat(sep=" ")
FN = {"f": plain}
@event.listens_for(engine, "connect")
def setup(conn, _):
    for p in ("journal_mode=WAL", "synchronous=NORMAL", "foreign_keys=ON", "cache_size=-65536"): conn.execute("PRAGMA " + p)
    conn.create_function("timezone", 2, lambda a, b: FN["f"](a, b), deterministic=True)
now = dt.datetime.now(dt.UTC)
with Session(engine) as s:
    cid = s.scalar(select(ItemCreator.creator_id).join(Event, Event.item_id == ItemCreator.item_id).order_by(Event.started_at.desc()).limit(1))
    print(s.scalar(select(func.count(Event.id))), "plays in the file")
today = now.date(); year = dt.timedelta(days=365)
def flt(days=None): return EventFilter(tz="Europe/Berlin", since=today - dt.timedelta(days=days) if days else None, until=today if days else None)
reads = {
  "timeline, newest 50": lambda s: list_timeline(s, now=now, flt=flt(), limit=50),
  "timeline of one creator, newest 50": lambda s: list_timeline(s, now=now, flt=flt(), limit=50, creator_id=cid),
  "by day, last 30 days": lambda s: totals.by_period(s, flt=flt(30), bucket="day"),
  "by week, last year": lambda s: totals.by_period(s, flt=flt(365), bucket="week"),
  "by month, ten years": lambda s: totals.by_period(s, flt=flt(3640), bucket="month"),
  "top 50 creators, last year": lambda s: totals.by_creator(s, flt=flt(365), sort="time", limit=50),
  "top 50 creators, all time": lambda s: totals.by_creator(s, flt=flt(), sort="time", limit=50),
  "top 50 items, all time": lambda s: totals.by_item(s, flt=flt(), sort="time", limit=50)}
for label, fn in ((("the tests' own function", plain),) if sys.argv[2] == "plain" else (("with the hour's offset remembered", quick),)):
    FN["f"] = fn; print(f"-- local day {label}")
    for name, read in reads.items():
        took = []
        for _ in range(3):
            with Session(engine) as s: a = time.perf_counter(); got = read(s); took.append(time.perf_counter() - a)
        print(f"{statistics.median(took) * 1000:8.0f} ms  {name} ({len(got[0]) if isinstance(got, tuple) else len(got)} rows)", flush=True)
