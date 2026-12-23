"""Invented history files for the loss cases."""
import json, zipfile
from pathlib import Path
root = Path("files").resolve(); root.mkdir(parents=True, exist_ok=True)
def w(vid, title, channel, cid, t):
    row = {"header": "YouTube", "title": f"Watched {title}", "titleUrl": f"https://www.youtube.com/watch?v={vid}", "time": t, "products": ["YouTube"], "activityControls": ["YouTube watch history"]}
    if channel: row["subtitles"] = [{"name": channel, "url": f"https://www.youtube.com/channel/{cid}"}]
    return row
def sp(uri, title, artist, album, ts, ms=200_000):
    return {"ts": ts, "ms_played": ms, "spotify_track_uri": f"spotify:track:{uri}", "master_metadata_track_name": title, "master_metadata_album_artist_name": artist, "master_metadata_album_album_name": album}
A = w("aaaaaaaaaaa", "The lost essay", "Mira", "UCmira1", "2019-05-02T18:00:00.000Z")
B = w("bbbbbbbbbbb", "Synth history", "Mira", "UCother2", "2021-03-04T18:00:00.000Z")
C = w("ccccccccccc", "New one", "Kanal", "UCkanal3", "2026-09-20T18:00:00.000Z")
D = w("ddddddddddd", "Seen in October", "Kanal", "UCkanal3", "2026-10-10T18:00:00.000Z")
gone = w("aaaaaaaaaaa", "https://www.youtube.com/watch?v=aaaaaaaaaaa", None, None, "2019-05-02T18:00:00.000Z")
def folder(name, rows):
    d = root / name; d.mkdir(exist_ok=True); (d / "watch-history.json").write_text(json.dumps(rows), encoding="utf-8"); return d
folder("september", [C, B, A]); folder("october", [D, C, B, gone]); folder("only-recent", [D, C])
folder("second-account", [w("xxxxxxxxxxx", "From the other account", "X", "UCx", "2017-01-01T10:00:00.000Z")])
two = root / "both-months"; (two / "sep").mkdir(parents=True, exist_ok=True); (two / "oct").mkdir(exist_ok=True)
(two / "sep/watch-history.json").write_text(json.dumps([C, B, A])); (two / "oct/watch-history.json").write_text(json.dumps([D, C, B, gone]))
s1 = [sp("S1", "Old love", "Die Ärzte", "Planet Punk", "2017-02-02T10:00:00Z"), sp("S2", "Second", "Björk", "Post", "2018-02-02T10:00:00Z")]
s2 = [sp("S3", "Later", "Someone", "Y", "2020-02-02T10:00:00Z")]
d = root / "spotify"; d.mkdir(exist_ok=True)
(d / "Streaming_History_Audio_2017-2018_0.json").write_text(json.dumps(s1), encoding="utf-8"); (d / "Streaming_History_Audio_2020_1.json").write_text(json.dumps(s2), encoding="utf-8")
print("files made")
