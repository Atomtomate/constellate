"""The readers kept "unchanged" against the small one, on the same files: same rows? how long? And patterns.

Run from view-drop with PYTHONPATH=api/src. No database: the row builder of the cut copy is used as it is
and its write is caught, so only reading and adding up are timed.
"""
import json, os, random, sys, time
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
os.environ["CONSTELLATE_DATABASE_URL"] = "sqlite://"
from constellate.importers import history as kept
from constellate.repos import candidates
from history_lean import plays

ROOT = Path(".").resolve()
work = ROOT / "view-drop" / "samples"; work.mkdir(exist_ok=True)

# A German file and one of awkward rows, made from the invented English one.
rows = json.loads((ROOT / "hist/y1/watch-history.json").read_bytes())
german = [{**r, "title": r["title"].removeprefix("Watched ") + (" " if i % 2 else "\u00a0") + "angesehen", "activityControls": ["Web- & App-Aktivitäten", "YouTube-Wiedergabeverlauf"]} for i, r in enumerate(rows)]
base = rows[0]; own = "https://www.youtube.com/watch?v=OwnUrl00001"
odd = [
    {**base, "details": [{"name": "From Google Ads"}]}, {**base, "details": [{"name": "Something new"}]},
    {**base, "title": "Watched " + own, "titleUrl": own}, {**base, "title": "Watched "}, {**base, "title": None},
    {**base, "titleUrl": None, "title": "Watched a video that has been removed"}, {**base, "title": "Viewed a post", "titleUrl": "https://www.youtube.com/post/Ugk"},
    {**base, "title": "Visited YouTube Music", "titleUrl": "https://music.youtube.com/"}, {**base, "title": "Used YouTube"}, {**base, "title": "Watched Watched Twice", "titleUrl": "https://music.youtube.com/watch?feature=share&v=Twice&t=5"},
    {**base, "subtitles": []}, {**base, "subtitles": [{"name": "No id", "url": "https://www.youtube.com/@noid"}], "titleUrl": "https://www.youtube.com/watch?v=NoChan"}, {**base, "time": "x"}, "junk", {**base, "title": 5},
]
for name, member, data in (("german", "Wiedergabeverlauf.json", german), ("odd", "watch-history.json", rows[:50] + odd)):
    (work / name).mkdir(exist_ok=True); (work / name / member).write_text(json.dumps(data), encoding="utf-8")
song = json.loads((ROOT / "hist/s1/Streaming_History_Audio_2016_1.json").read_bytes())[:50]; s = song[0]
odd = [{**s, "master_metadata_track_name": None}, {**s, "spotify_track_uri": None}, {**s, "spotify_track_uri": "spotify:local:x"}, {**s, "ms_played": "5"}, {**s, "ts": "x"}, {**s, "master_metadata_album_artist_name": " "},
       {**s, "spotify_track_uri": None, "spotify_episode_uri": "spotify:episode:E1", "episode_name": "Nine", "episode_show_name": "Show"}, "junk"]
(work / "oddsp").mkdir(exist_ok=True); (work / "oddsp" / "Streaming_History_Audio_2020_0.json").write_text(json.dumps(song + odd), encoding="utf-8")

caught = {}
class NoSession:
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def commit(self): pass
kept.SessionLocal = NoSession; kept.configure_logging = lambda: None
candidates.replace = lambda s, service, rows: caught.__setitem__(service, rows)
import logging; logging.disable(logging.CRITICAL)

def small(path):
    out = {}
    for p in plays(path):
        if p is None: continue
        r = out.setdefault((p.service + ":" + p.kind, p.value, p.at.year), [0, None, p.at, p.at, None, None, None])
        r[0] += 1
        if p.ms is not None: r[1] = (r[1] or 0) + p.ms
        r[2] = min(r[2], p.at)
        if p.at >= r[3] or r[4] is None: r[3:] = [max(p.at, r[3]), p.kind, p.title[:500], p.creator and p.creator[:300]]
    return out

fixtures = ROOT / "view-drop/api/tests/fixtures"
for label, path in {"Spotify, whole": ROOT / "hist/sp", "YouTube, whole": ROOT / "hist/yt", "YouTube, German": work / "german", "YouTube, awkward rows": work / "odd", "Spotify, awkward rows": work / "oddsp", "repo's Spotify fixture": fixtures / "spotify_export", "repo's YouTube fixture": fixtures / "youtube_takeout"}.items():
    caught.clear(); a = time.perf_counter(); sys.stdout = open(os.devnull, "w"); code = kept.main([str(path)]); sys.stdout = sys.__stdout__; t_kept = time.perf_counter() - a
    want = {(r["namespace"], r["value"], r["year"]): [r["plays"], r["played_ms"], r["first_at"], r["last_at"], str(r["kind"]), r["title"], r["creator"]] for rows in caught.values() for r in rows}
    a = time.perf_counter(); got = small(path); t_small = time.perf_counter() - a
    print(f"{label}: exit {code}, rows {len(want)} / {len(got)}, same: {want == got}; kept {t_kept:.1f} s, small {t_small:.1f} s")
    if want != got: print("   differs:", [(k, want.get(k), got.get(k)) for k in set(want) | set(got) if want.get(k) != got.get(k)][:3])

# Patterns, straight from the files. No table, no import, nothing stored.
a = time.perf_counter()
everything = [p for path in (ROOT / "hist/sp", ROOT / "hist/yt") for p in plays(path) if p]
read = time.perf_counter() - a; a = time.perf_counter()
month, hour, who, first, last = Counter(), Counter(), defaultdict(Counter), {}, {}
for p in everything:
    month[p.service, p.at.year, p.at.month] += p.ms or 0; hour[p.at.weekday(), p.at.hour] += 1
    maker = (p.service, p.creator); who[p.at.year][maker] += 1
    first[maker] = min(first.get(maker, p.at), p.at); last[maker] = max(last.get(maker, p.at), p.at)
top = {y: c.most_common(5) for y, c in who.items()}
found = Counter(d.year for d in first.values())
total = sum(who.values(), Counter()); end = max(last.values())
forgotten = [m for m, n in total.most_common() if n >= 50 and end - last[m] > timedelta(days=365)]
everything.sort(key=lambda p: p.at); runs = Counter(); streak = 1
for one, two in zip(everything, everything[1:]):
    streak = streak + 1 if (one.creator, one.service) == (two.creator, two.service) and two.at - one.at < timedelta(hours=1) else 1
    if streak == 5: runs[two.service, two.creator] += 1
print(f"patterns over {len(everything)} plays: read {read:.1f} s, work out {time.perf_counter() - a:.1f} s; {len(month)} months, top of {len(top)} years, new creators in {len(found)} years, {len(forgotten)} forgotten, {len(runs)} binges")
print("creators in the list:", Counter(m[0] for m in total), "| channels with an address in the file:", len({p.creator_id for p in everything if p.creator_id}))
