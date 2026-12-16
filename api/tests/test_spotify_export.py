import datetime as dt
import json
import shutil
import zipfile
from pathlib import Path

import pytest
from sqlalchemy import func, select

from constellate.config import settings
from constellate.importers import spotify_export as command
from constellate.models import Event, Item, Observation
from constellate.sources.spotify_export import BATCH_SIZE, SpotifyExportFile
from factories import OWNER

FIXTURES = Path(__file__).parent / "fixtures" / "spotify_export"
AUDIO = FIXTURES / "Streaming_History_Audio_2026_0.json"
GOOD = {
    "ts": "2026-03-05T10:00:00Z",
    "ms_played": 5000,
    "spotify_track_uri": "spotify:track:G0odTrack1",
    "master_metadata_track_name": "Good Song",
}
# The fixture's eight plays, newest first: start, kind, title, creator.
PLAYS = [
    ("2026-03-03T07:59:00Z", "track", "Gamma Song", ["Test Artist Three"]),
    ("2026-03-02T09:59:15Z", "track", "Alpha Song", ["Test Artist One"]),
    ("2026-03-02T09:00:00Z", "track", "Beta Song", ["Test Artist Two"]),
    ("2026-03-01T12:59:59Z", None, None, None),
    ("2026-03-01T12:59:58Z", None, None, None),
    ("2026-03-01T11:58:00Z", "chapter", "Chapter One", ["Invented Book"]),
    ("2026-03-01T10:50:00Z", "episode", "Episode Nine", ["Invented Show"]),
    ("2026-03-01T10:00:00Z", "track", "Alpha Song", ["Test Artist One"]),
]
TOTAL_MS = 30000 + 600000 + 120000 + 1000 + 2000 + 0 + 45000 + 60000


@pytest.fixture(autouse=True)
def _store(monkeypatch, session_factory):
    monkeypatch.setattr(settings, "owner_id", OWNER)
    monkeypatch.setattr(command, "SessionLocal", session_factory)


def counts(session_factory) -> tuple[int, int, int]:
    with session_factory() as s:
        return tuple(
            s.scalar(select(func.count()).select_from(model))
            for model in (Event, Observation, Item)
        )


def write(path: Path, records) -> Path:
    path.write_text(json.dumps(records))
    return path


def run(path, capsys) -> tuple[int, str, str]:
    status = command.main([str(path)])
    out = capsys.readouterr()
    return status, out.out, out.err


def test_the_export_is_stored_as_exactly_its_plays_and_a_second_run_adds_nothing(
    client, session_factory, capsys
):
    status, out, _ = run(FIXTURES, capsys)
    assert status == 0
    assert "Streaming_History_Audio_2026_0.json: ok; new 7" in out
    assert "Streaming_History_Video_2026.json: ok; new 1" in out

    events = client.get("/events", params={"limit": 200}).json()["items"]
    shown = [
        (
            e["started_at"],
            e["item"] and e["item"]["kind"],
            e["item"] and e["item"]["title"],
            e["item"] and [c["name"] for c in e["item"]["creators"]],
        )
        for e in events
    ]
    assert shown == PLAYS
    album = next(e["item"] for e in events if e["item"] and e["item"]["title"] == "Beta Song")
    assert album["detail"] == {"album": "Second Album"}
    assert next(e for e in events if e["item"] is None)["duration_ms"] in (1000, 2000)
    periods = client.get(
        "/totals/periods", params={"since": "2026-03-01", "until": "2026-03-03"}
    ).json()["items"]
    assert sum(p["event_count"] for p in periods) == len(PLAYS)
    assert sum(p["measured_ms"] for p in periods) == TOTAL_MS

    before = counts(session_factory)
    status, out, _ = run(FIXTURES, capsys)
    assert status == 0
    assert out.count("already imported\n") == 2
    assert counts(session_factory) == before


def test_the_same_plays_cut_into_other_files_are_all_duplicates(session_factory, capsys, tmp_path):
    run(FIXTURES, capsys)
    before = counts(session_factory)
    plays = json.loads(AUDIO.read_text())
    write(tmp_path / "Streaming_History_Audio_a.json", plays[:3])
    write(tmp_path / "Streaming_History_Audio_b.json", plays[2:])
    status, out, _ = run(tmp_path, capsys)
    assert status == 0
    assert "duplicate 3" in out and "duplicate 5" in out
    assert "new" not in out
    assert counts(session_factory) == before


def test_raw_keeps_the_record_but_never_an_ip_address(session_factory, capsys):
    run(FIXTURES, capsys)
    with session_factory() as s:
        raws = list(s.scalars(select(Observation.raw)))
    assert len(raws) == len(PLAYS)
    assert not any("ip_addr" in raw or "203.0.113" in json.dumps(raw) for raw in raws)
    assert all(raw["conn_country"] == "SE" for raw in raws)
    assert {raw["offline_timestamp"] for raw in raws} == {0, 1772359200, 1772524800000}


@pytest.mark.parametrize(
    "bad",
    [
        {k: v for k, v in GOOD.items() if k != "ts"},
        {**GOOD, "ts": "yesterday"},
        {**GOOD, "ts": 1772359200},
        {**GOOD, "ts": "2026-03-05T10:00:00"},
        {**GOOD, "ts": "0001-01-01T00:00:00Z", "ms_played": 1000},
        {k: v for k, v in GOOD.items() if k != "ms_played"},
        {**GOOD, "ms_played": -1},
        {**GOOD, "ms_played": 10**30},
        {**GOOD, "ms_played": True},
        {**GOOD, "ms_played": "5000"},
        {**GOOD, "ms_played": 1.5},
        {**GOOD, "master_metadata_track_name": 7},
        {**GOOD, "master_metadata_track_name": "Nul\x00Song"},
        "not an object",
        [GOOD],
    ],
)
def test_a_record_that_cannot_be_a_draft_is_rejected_and_the_good_one_beside_it_stored(
    session_factory, capsys, tmp_path, bad
):
    status, out, _ = run(write(tmp_path / "x.json", [bad, GOOD]), capsys)
    assert status == 0
    assert "partial; new 1, rejected 1" in out
    assert counts(session_factory) == (1, 1, 1)


@pytest.mark.parametrize(
    ("record", "key_starts", "in_key"),
    [
        (
            {**GOOD, "spotify_track_uri": "spotify:local:a:b:c"},
            "spotify-export:-@2026-03-05T10:00:00Z#",
            16,
        ),
        (
            {k: v for k, v in GOOD.items() if k != "master_metadata_track_name"},
            "spotify-export:spotify:track:G0odTrack1@2026-03-05T10:00:00Z",
            0,
        ),
    ],
)
def test_a_play_without_a_usable_item_is_stored_with_none_and_its_own_key(
    session_factory, capsys, tmp_path, record, key_starts, in_key
):
    assert run(write(tmp_path / "x.json", [record]), capsys)[0] == 0
    assert counts(session_factory) == (1, 1, 0)
    with session_factory() as s:
        key = s.scalar(select(Observation.record_key))
    assert key.startswith(key_starts)
    assert len(key) - len(key_starts) == in_key


@pytest.mark.parametrize("layout", ["zip", "directory", "file"])
def test_a_zip_a_directory_and_a_single_file_all_import(session_factory, capsys, tmp_path, layout):
    decoys = {"Read_Me_First.pdf": b"%PDF", "Streaming_History_Podcast_0.json": b"[1]"}
    if layout == "zip":
        target = tmp_path / "my_spotify_data.zip"
        with zipfile.ZipFile(target, "w") as archive:
            for path in FIXTURES.iterdir():
                archive.write(path, f"Spotify Extended Streaming History/{path.name}")
            for name, data in decoys.items():
                archive.writestr(f"Spotify Extended Streaming History/{name}", data)
    elif layout == "directory":
        target = tmp_path / "export"
        shutil.copytree(FIXTURES, target / "nested")
        for name, data in decoys.items():
            (target / name).write_bytes(data)
    else:
        target = tmp_path / "whatever.json"
        shutil.copy(AUDIO, target)
    assert run(target, capsys)[0] == 0
    assert counts(session_factory)[0] == (7 if layout == "file" else len(PLAYS))


def test_a_corrupt_file_fails_alone_and_the_good_one_beside_it_is_stored(
    session_factory, capsys, tmp_path
):
    (tmp_path / "Streaming_History_Audio_0.json").write_bytes(b'{"secret": nope')
    write(tmp_path / "Streaming_History_Audio_1.json", [GOOD])
    write(tmp_path / "Streaming_History_Video_0.json", {"not": "a list"})
    status, out, err = run(tmp_path, capsys)
    assert status == 1
    assert "Streaming_History_Audio_1.json: ok; new 1" in out
    assert "Streaming_History_Audio_0.json: failed (JSONDecodeError)" in err
    assert "Streaming_History_Video_0.json: failed (ValueError)" in err
    assert "secret" not in out + err
    assert counts(session_factory)[0] == 1


def test_an_unset_owner_is_named_as_the_reason(monkeypatch, session_factory, capsys):
    monkeypatch.setattr(settings, "owner_id", None)
    status, _, err = run(AUDIO, capsys)
    assert status == 1
    assert "CONSTELLATE_OWNER_ID" in err


@pytest.mark.parametrize("empty", ["directory", "missing"])
def test_nothing_to_import_is_a_message_and_exit_1(capsys, tmp_path, empty):
    status, out, err = run(tmp_path if empty == "directory" else tmp_path / "gone", capsys)
    assert (status, out) == (1, "")
    assert err


def test_a_file_over_the_size_cap_is_refused_unread_and_the_rest_go_on(
    monkeypatch, session_factory, capsys, tmp_path
):
    monkeypatch.setattr(command, "MAX_FILE_BYTES", 50)
    write(tmp_path / "Streaming_History_Audio_0.json", [GOOD])
    (tmp_path / "Streaming_History_Audio_1.json").write_text("[]")
    status, out, err = run(tmp_path, capsys)
    assert status == 1
    assert "Streaming_History_Audio_0.json: failed (over 50 bytes)" in err
    assert "Streaming_History_Audio_1.json: ok; no records" in out
    assert counts(session_factory)[0] == 0


def test_a_long_file_arrives_oldest_first_and_whole_with_its_rejects_counted_once():
    start = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
    plays = [
        {
            **GOOD,
            "spotify_track_uri": f"spotify:track:T{n}",
            "ts": (start + dt.timedelta(minutes=n)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        for n in range(2 * BATCH_SIZE + 3)
    ]
    shuffled = [*plays[1::2], "junk", *plays[::2], {"ts": "x"}]
    batches = list(SpotifyExportFile("f.json", json.dumps(shuffled).encode()).fetch())
    assert [len(b.drafts) for b in batches] == [BATCH_SIZE, BATCH_SIZE, 3]
    assert [b.rejected for b in batches] == [2, 0, 0]
    starts = [d.started_at for b in batches for d in b.drafts]
    assert starts == sorted(starts) and len(set(starts)) == len(plays)


def test_a_file_with_no_records_still_yields_a_run():
    batches = list(SpotifyExportFile("f.json", b"[]").fetch())
    assert [(len(b.drafts), b.rejected, b.cursor) for b in batches] == [(0, 0, None)]
