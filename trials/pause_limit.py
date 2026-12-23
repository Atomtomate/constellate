"""How long may a pause be? What each limit loses in a hole of two days, and leaves double after a night."""
import gzip, json, random
from pathlib import Path
here = Path(__file__).parent
HOUR, DAY = 3_600_000, 86_400_000
def exported(truth, held):
    return sorted(((truth[i]["end"] // 1000 * 1000 - truth[i]["heard"], truth[i]["end"] // 1000 * 1000, truth[i]["uri"]) for i in held), key=lambda s: s[1])
def refined(x, spans, limit):
    a = x["start"]; b = x.get("end", a + 30_000); need = min(15_000, x.get("ms", b - a) / 2)
    if any(min(b, hi) - max(a, lo) > need for lo, hi, _ in spans): return True
    rest = next((s for s in spans if s[1] > b), None)
    return rest is not None and rest[0] - b <= limit and rest[2] == x["uri"]
def near(x, spans):
    lo = next((n for n, s in enumerate(spans) if s[1] > x["start"] - 2 * HOUR), len(spans)); return spans[lo: lo + 60]
limits = {"an hour": HOUR, "12 hours": 12 * HOUR, "a day": DAY, "none": 10 ** 15}
lost, holes = {k: {"sampler": 0, "scrobbles": 0} for k in limits}, 0
double, nights = {k: {"sampler": 0, "scrobbles": 0} for k in limits}, 0
for seed in (1, 2, 3):
    c = json.loads(gzip.decompress((here / f"case-{seed}.json.gz").read_bytes())); truth, start = c["truth"], c["start"]; rng = random.Random(seed)
    for _ in range(68):
        a = start + rng.uniform(1, 17) * DAY; gone = {i for i, p in enumerate(truth) if a <= p["begin"] < a + 2 * DAY}
        spans = exported(truth, set(range(len(truth))) - gone); holes += 1
        for kind, live in (("sampler", c["live"]), ("scrobbles", c["scrobbles"])):
            some = [x for x in live if x["of"] in gone]
            for k, limit in limits.items(): lost[k][kind] += sum(refined(x, near(x, spans), limit) for x in some)
    # the day's last song, paused in its middle and resumed the next morning: one row in the export
    whole = exported(truth, range(len(truth)))
    for i in range(len(truth) - 1):
        p, after = truth[i], truth[i + 1]
        if after["begin"] - p["end"] < 5 * HOUR or p["heard"] < 60_000: continue
        nights += 1; half, end = p["heard"] // 2, after["begin"] - 5000
        row = (p["end"] // 1000 * 1000 - p["heard"], p["end"] // 1000 * 1000, p["uri"])
        spans = sorted([s for s in whole if s != row] + [(end - p["heard"], end, p["uri"])], key=lambda s: s[1])
        for k, limit in limits.items():
            piece = {"start": p["begin"], "end": p["begin"] + half, "ms": half, "uri": p["uri"]}
            double[k]["sampler"] += not refined(piece, near(piece, spans), limit)
            scrobble = {"start": p["begin"], "uri": p["uri"]}
            double[k]["scrobbles"] += not refined(scrobble, near(scrobble, spans), limit)
print(f"{holes} holes of two days, {nights} nights")
for k in limits: print(f"  limit {k:9} lost in the holes: sampler {lost[k]['sampler']:3}, scrobbles {lost[k]['scrobbles']:3} | double after a night: sampler {double[k]['sampler']:3}, scrobbles {double[k]['scrobbles']:3}")
