"""An invented Spotify export: make_export.py <out.json> <plays> <seed> [skip-first]; the same seed gives the same plays."""
import datetime as dt, json, random, sys
out, n, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
r = random.Random(seed)
artists = [f"Artist {i}" for i in range(max(20, n // 60))]
songs = [(f"Song {i}", r.choice(artists), f"Album {i // 11}", f"spotify:track:{i:022d}", r.randint(120_000, 330_000)) for i in range(max(50, n // 8))]
weights = [1 / (i + 5) for i in range(len(songs))]
t = dt.datetime(2016, 1, 1, 8, tzinfo=dt.UTC); rows = []
for song in r.choices(songs, weights, k=n):
    name, artist, album, uri, length = song
    ms = length if r.random() < .75 else r.randint(1_000, length)
    t += dt.timedelta(milliseconds=ms + (r.randint(0, 2_000) if r.random() < .93 else r.randint(600_000, 40_000_000)))
    rows.append({"ts": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "platform": "Android OS 14 API 34 (samsung, SM-S911B)", "ms_played": ms, "conn_country": "DE",
      "ip_addr": "0.0.0.0", "master_metadata_track_name": name, "master_metadata_album_artist_name": artist, "master_metadata_album_album_name": album,
      "spotify_track_uri": uri, "episode_name": None, "episode_show_name": None, "spotify_episode_uri": None, "audiobook_title": None, "audiobook_uri": None,
      "audiobook_chapter_uri": None, "audiobook_chapter_title": None, "reason_start": "trackdone", "reason_end": "trackdone" if ms == length else "fwdbtn",
      "shuffle": False, "skipped": ms != length, "offline": False, "offline_timestamp": None, "incognito_mode": False})
json.dump(rows, open(out, "w", encoding="utf-8"))
print(len(rows), "plays", len({x["spotify_track_uri"] for x in rows}), "songs, until", rows[-1]["ts"])
