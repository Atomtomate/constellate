"""Two overlapping history files of different years: does reading both count a play twice? The readers' own key decides."""
import json, time
from pathlib import Path
from constellate.sources.spotify_export import SpotifyExportFile
from constellate.sources.youtube_takeout import YoutubeTakeoutFile
for cls, path in ((SpotifyExportFile, "hist/s1/Streaming_History_Audio_2016_1.json"), (YoutubeTakeoutFile, "hist/y1/watch-history.json")):
    rows = json.loads(Path(path).read_text(encoding="utf-8")); n = len(rows); old, new = rows[: n * 2 // 3], rows[n // 3 :]; plays = {}
    for part in (old, new):
        for batch in cls(json.dumps(part).encode()).fetch():
            for d in batch.drafts: plays[d.record_key] = d
    print(f"{path.split('/')[1]}: {len(old)} + {len(new)} records in two files, {len(plays)} plays of {n}")
