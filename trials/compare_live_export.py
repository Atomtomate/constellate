"""Put invented listening through the importer: which live plays end up double, which are lost?

usage: python compare_live_export.py <api folder to test> <work folder> <seed 1-3> [case ...]
A case is whole, nights, gap, holes, ends, unreadable or late.
Run it with the PYTHONPATH and venv of that api folder. "+lastfm" behind a case adds the scrobbles.
In "nights" the day's last song is paused in its middle and resumed in the morning: one row in the
export, two plays for the sampler. A case takes 5 to 15 s; run the seeds side by side.
"""
import contextlib, gzip, io, json, os, random, shutil, sqlite3, subprocess, sys, time, uuid
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

api, work, seed = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])
CASES = sys.argv[4:] or [f"{c}+lastfm" for c in ("whole", "nights", "gap", "holes", "ends", "unreadable", "late")]
shutil.rmtree(work / f"s{seed}", ignore_errors=True)
work = work / f"s{seed}"; work.mkdir(parents=True)
os.environ["CONSTELLATE_OWNER_ID"] = str(uuid.UUID(int=1))
template = work / "template.db"
env = {**os.environ, "CONSTELLATE_DATABASE_URL": f"sqlite:///{template.as_posix()}", "PYTHONPATH": str(api / "src")}
subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=api, env=env, check=True, capture_output=True)
db = work / "log.db"
os.environ["CONSTELLATE_DATABASE_URL"] = f"sqlite:///{db.as_posix()}"
from constellate.db import SessionLocal, engine
from constellate.domain.draft import Batch, CreatorHint, DraftEvent, ItemHint, Ref
from constellate.domain.matching import name_key
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.importers import spotify_export
from constellate.services.ingest import ingest

DAY = 86_400_000
case = json.loads(gzip.decompress((Path(__file__).parent / f"case-{seed}.json.gz").read_bytes()))
truth, start = case["truth"], case["start"]
first15 = [i for i, p in enumerate(truth) if p["end"] <= start + 15 * DAY]
rng = random.Random(seed)
playing = [i for i in first15[60:-60] if truth[i + 1]["begin"] - truth[i]["end"] <= 5000]  # music goes on
hole_at = []
for i in rng.sample(playing, len(playing)):
    if len(hole_at) < 12 and all(abs(i - j) > 15 for j in hole_at): hole_at.append(i)
in_hole = {j for i in hole_at for j in range(i + 1, i + 6)}
ends_at = max(i for i in playing if i < first15[-1] - 40)
KEEP = {
    "whole": lambda i: True, "nights": lambda i: True, "late": lambda i: True, "unreadable": lambda i: True,
    "gap": lambda i: not start + 8 * DAY <= truth[i]["begin"] < start + 10 * DAY,
    "holes": lambda i: i not in in_hole, "ends": lambda i: i <= ends_at,
}

resumed = {}  # play -> (when its first part ended, when its second began, when that ended)
by_play = defaultdict(list)
for x in case["live"]: by_play[x["of"]].append(x)
for i in first15[:-1]:
    p, after = truth[i], truth[i + 1]
    if after["begin"] - p["end"] > 5 * 3_600_000 and len(by_play[i]) == 1 and p["heard"] > 60_000:
        half = p["heard"] // 2
        if by_play[i][0]["start"] > p["begin"] + half - 5000: continue  # the sampler saw it too late
        resumed[i] = (p["begin"] + half, after["begin"] - 5000 - half, after["begin"] - 5000)

def t(ms): return datetime.fromtimestamp(ms / 1000, UTC)
def hint(i, role):
    p = truth[i]; track = p["uri"].startswith("spotify:track")
    ref = Ref("spotify:artist-name" if track else "spotify:show-name", name_key(p["by"]))
    credit = CreatorHint(p["by"], CreatorKind.ARTIST if track else CreatorKind.SHOW, role if track else CreatorRole.SHOW, 0, ref)
    return ItemHint(ItemKind.TRACK if track else ItemKind.EPISODE, p["name"], {}, (credit,))
def ref(uri): ns, v = uri.rsplit(":", 1); return Ref(ns, v)
index = {p["uri"]: i for i, p in enumerate(truth)}
def halves(x):
    first_end, second_start, second_end = resumed[x["of"]]
    return [x | {"end": first_end, "ms": first_end - x["start"]}, x | {"key": x["key"] + "/2", "start": second_start, "end": second_end, "ms": second_end - second_start}]
def sampled_as(plays): return [DraftEvent(source="spotify-poller", record_key=x["key"], item_ref=ref(x["uri"]), item_hint=hint(index[x["uri"]], CreatorRole.ALBUM_ARTIST),
    started_at=t(x["start"]), duration_ms=x["ms"], duration_basis=DurationBasis.MEASURED, raw={}, ended_at=t(x["end"])) for x in plays]
sampled = sampled_as(case["live"])
over_night = sampled_as([y for x in case["live"] for y in (halves(x) if x["of"] in resumed else [x])])
scrobbled = [DraftEvent(source="lastfm-scrobbles", record_key=x["key"], item_ref=Ref("lastfm:track", name_key(truth[x["of"]]["by"]) + "|" + name_key(truth[x["of"]]["name"])),
    item_hint=hint(x["of"], CreatorRole.ARTIST), started_at=t(x["start"]), duration_ms=None, duration_basis=DurationBasis.TO_END, raw={}) for x in case["scrobbles"]]
of = {x["key"]: x["of"] for x in case["live"] + case["scrobbles"]} | {x["key"] + "/2": x["of"] for x in case["live"]}

def feed(key, drafts, size=40):
    batches = lambda cursor=None: iter(Batch(tuple(drafts[n:n + size]), {"n": n}) for n in range(0, len(drafts), size))
    with SessionLocal() as s: return ingest(s, SimpleNamespace(key=key, service="spotify", fetch=batches)).counts

def run(name):
    kind, _, lastfm = name.partition("+")
    engine.dispose(); shutil.copy(template, db)
    exported_of, held, rows = {}, set(), []
    for i in first15:
        p = truth[i]
        if not KEEP[kind](i): continue
        end = resumed[i][2] if kind == "nights" and i in resumed else p["end"]
        what = p["uri"].split(":")[1]; row = {"ts": t(end).strftime("%Y-%m-%dT%H:%M:%SZ"), "ms_played": p["heard"], "offline": False, "offline_timestamp": None, f"spotify_{what}_uri": p["uri"]}
        if what == "track": row |= {"master_metadata_track_name": p["name"], "master_metadata_album_artist_name": p["by"], "master_metadata_album_album_name": "Album"}
        else: row |= {"episode_name": p["name"], "episode_show_name": p["by"]}
        exported_of[(p["uri"], row["ts"], p["heard"])] = i
        if kind == "unreadable" and i % 97 == 5: row["ms_played"] = "?"
        else: held.add(i)
        rows.append(row)
    folder = work / "export"; shutil.rmtree(folder, ignore_errors=True); folder.mkdir()
    (folder / "Streaming_History_Audio_2026_0.json").write_text(json.dumps(rows))
    began = time.perf_counter()
    live = [lambda: feed("spotify-poller", over_night if kind == "nights" else sampled)] + ([lambda: feed("lastfm-scrobbles", scrobbled)] if lastfm else [])
    def export():
        with contextlib.redirect_stdout(io.StringIO()) as said: spotify_export.main([str(folder)])
        return said.getvalue()
    for step in ([export] + live if kind == "late" else live + [export]): step()
    took = time.perf_counter() - began
    con = sqlite3.connect(db); events = defaultdict(list); per_play = Counter()
    for e, key, k in con.execute("SELECT o.event_id, s.key, o.record_key FROM observation o JOIN source s ON s.id = o.source_id"): events[e].append((key, k))
    for seen in events.values():
        mine = next((k for key, k in seen if key == "spotify-export"), None)
        if mine is None: per_play[of[seen[0][1]]] += 1
        else:
            uri, rest = mine.split("spotify-export:")[1].split("@"); per_play[exported_of[(uri, rest.split("/")[0], int(rest.split("/")[1].split("#")[0]))]] += 1
    seen_live = {x["of"] for x in case["live"] if x["of"] is not None} | ({x["of"] for x in case["scrobbles"]} if lastfm else set())
    named = con.execute("""SELECT count(*) FROM item_ref r WHERE r.namespace = 'lastfm:track' AND NOT EXISTS (SELECT 1 FROM item_ref q WHERE q.item_id = r.item_id AND q.namespace = 'spotify:track')
        AND EXISTS (SELECT 1 FROM item a JOIN item b ON b.title = a.title AND b.id != a.id JOIN item_ref q ON q.item_id = b.id AND q.namespace = 'spotify:track' WHERE a.id = r.item_id)""").fetchone()[0]
    con.close()
    double = sum(per_play[i] - 1 for i in held if per_play[i] > 1)
    lost = sum(per_play[i] == 0 for i in seen_live - held); missing = sum(per_play[i] == 0 for i in held)
    print(f"seed {seed} {name:18} exported {len(held):4} | double {double:3} | lost {lost:3} | exported but missing {missing} | songs listed twice {named:3} | {took:4.1f} s", flush=True)

for name in CASES: run(name)
