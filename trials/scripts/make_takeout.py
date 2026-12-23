"""An invented Takeout watch history: make_takeout.py <out.json> <watches> <seed>. Most videos are seen once, as in a real one."""
import datetime as dt, json, random, sys
out, n, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); r = random.Random(seed)
channels = [(f"Channel {i}", f"UC{i:022d}") for i in range(max(20, n // 25))]; cw = [1 / (i + 3) for i in range(len(channels))]
videos = [(f"Video number {i} with a title of usual length", f"v{i:010d}", c) for i, c in enumerate(r.choices(channels, cw, k=int(n * .85)))]
t = dt.datetime(2026, 7, 1, tzinfo=dt.UTC); rows = []
for i in range(n):
    title, vid, (name, cid) = videos[i] if i < len(videos) else r.choice(videos)
    t -= dt.timedelta(seconds=r.randint(60, 9000))
    rows.append({"header": "YouTube", "title": f"Watched {title}", "titleUrl": f"https://www.youtube.com/watch?v={vid}", "subtitles": [{"name": name, "url": f"https://www.youtube.com/channel/{cid}"}],
                 "time": t.strftime("%Y-%m-%dT%H:%M:%S.123Z"), "products": ["YouTube"], "activityControls": ["YouTube watch history"]})
json.dump(rows, open(out, "w", encoding="utf-8")); print(len(rows), "watches", len({x["titleUrl"] for x in rows}), "videos")
