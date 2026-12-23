"""Patterns from the two history files alone, with the cut copy's readers and no database: evenings, seasons, chapters."""
import time, sys
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo
from constellate.sources.spotify_export import SpotifyExportFile as SpotifyExport
from constellate.sources.youtube_takeout import YoutubeTakeoutFile as YoutubeTakeout
zone = ZoneInfo("Europe/Berlin"); a = time.perf_counter(); plays = []
import inspect
for adapter, path in ((SpotifyExport, "hist/sp/Streaming_History_Audio_2016_1.json"), (YoutubeTakeout, "hist/yt/watch-history.json")):
    for batch in adapter(Path(path).read_bytes()).fetch(None) if "cursor" in inspect.signature(adapter.fetch).parameters else adapter(Path(path).read_bytes()).fetch():
        for d in batch.drafts:
            if d.item_hint and d.item_hint.creators: plays.append((d.started_at.astimezone(zone), d.item_hint.creators[0].name, d.duration_ms or 0))
print(f"{len(plays)} single plays with their times, read in {time.perf_counter() - a:.1f} s"); a = time.perf_counter()
part, season, month, total = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter), Counter()
for t, who, ms in plays:
    total[who] += 1; part[who]["night" if t.hour < 6 else "morning" if t.hour < 12 else "afternoon" if t.hour < 18 else "evening"] += 1; season[who][t.month % 12 // 3] += 1; month[t.year * 12 + t.month][who] += 1
allp = sum((part[w] for w in part), Counter()); n = len(plays)
evening = sorted(((part[w]["evening"] / total[w]) / (allp["evening"] / n), w) for w in total if total[w] > 200)[-3:]
chapters = sum(1 for m in month if month[m].most_common(1)[0][1] > 0.05 * sum(month[m].values()))
print(f"evening, season and chapter per artist and channel: {time.perf_counter() - a:.1f} s, {len(total)} creators, {len(month)} months, {chapters} with a leader")
