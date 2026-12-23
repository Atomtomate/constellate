import datetime as dt
import json
import shutil
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError

from constellate.config import settings
from constellate.domain.draft import Batch, CreatorHint, DraftEvent, ItemHint, Ref
from constellate.domain.matching import NAME_REF_NAMESPACE, name_key
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.importers import files
from constellate.importers import spotify_export as command
from constellate.models import CreatorRef, Event, Item, Observation, Source
from constellate.repos.events import lock_service
from constellate.services.ingest import ingest
from constellate.services.retention import delete_unexported
from constellate.sources.records import BATCH_SIZE
from constellate.sources.spotify_export import SpotifyExportFile, parse_record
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
    (
        "2026-03-03T07:59:00Z",
        "track",
        "Gamma Song",
        [("Test Artist Three", "artist", "album-artist")],
    ),
    ("2026-03-02T09:00:00Z", "track", "Beta Song", [("Test Artist Two", "artist", "album-artist")]),
    ("2026-03-01T12:59:59Z", None, None, None),
    ("2026-03-01T12:59:58Z", None, None, None),
    ("2026-03-01T11:58:00Z", "chapter", "Chapter One", [("Invented Book", "show", "show")]),
    ("2026-03-01T10:50:00Z", "episode", "Episode Nine", [("Invented Show", "show", "show")]),
    (
        "2026-03-01T10:00:00Z",
        "track",
        "Alpha Song",
        [("Test Artist One", "artist", "album-artist")],
    ),
]
# Made offline, by its device's clock at that same time, and reported a day later.
PLAYS.append(PLAYS[-1])
TOTAL_MS = 30000 + 600000 + 120000 + 1000 + 2000 + 0 + 45000 + 60000
EXPORT, POLLER, LASTFM = "spotify-export", "spotify-poller", "lastfm-scrobbles"


@pytest.fixture(autouse=True)
def _store(monkeypatch, session_factory):
    monkeypatch.setattr(settings, "owner_id", OWNER)
    monkeypatch.setattr(command, "SessionLocal", session_factory)
    monkeypatch.setattr(command, "configure_logging", lambda: None)  # once per process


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


def at(minute) -> dt.datetime:
    return dt.datetime(2026, 4, 1, tzinfo=dt.UTC) + dt.timedelta(minutes=minute)


def live(session_factory, source, *plays):
    """Store (title, minute) plays as this live source has them; only the poller sees an end."""
    artist = Ref("spotify:artist-name", name_key("Test Artist One"))
    credit = CreatorHint("Test Artist One", CreatorKind.ARTIST, CreatorRole.ARTIST, 0, artist)
    polled = source == POLLER
    drafts = tuple(
        DraftEvent(
            source=source,
            record_key=f"{source}:{title}@{minute}",
            item_ref=Ref("spotify:track", title)
            if polled
            else Ref(NAME_REF_NAMESPACE, f"test artist one|{name_key(title)}"),
            item_hint=ItemHint(ItemKind.TRACK, title, {}, (credit,)),
            started_at=at(minute),
            duration_ms=180_000 if polled else None,
            duration_basis=DurationBasis.MEASURED if polled else DurationBasis.TO_END,
            raw={},
            ended_at=at(minute + 3) if polled else None,
        )
        for title, minute in plays
    )
    adapter = SimpleNamespace(key=source, service="spotify", fetch=lambda cursor: [Batch(drafts)])
    with session_factory() as s:
        ingest(s, adapter)


def exported(*plays) -> list[dict]:
    """The records of (title, minute) plays by the same artist, three minutes each."""
    return [
        {
            "ts": at(minute + 3).isoformat(),
            "ms_played": 180_000,
            "spotify_track_uri": f"spotify:track:{title}",
            "master_metadata_track_name": title,
            "master_metadata_album_artist_name": "Test Artist One",
        }
        for title, minute in plays
    ]


def held(session_factory) -> set[tuple[str, str]]:
    """Every observation as its event's title and its source."""
    with session_factory() as s:
        rows = s.execute(
            select(Item.title, Source.key)
            .join(Event, Event.item_id == Item.id)
            .join(Observation, Observation.event_id == Event.id)
            .join(Source, Source.id == Observation.source_id)
        )
        return {tuple(row) for row in rows}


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
            e["item"] and [(c["name"], c["kind"], c["role"]) for c in e["item"]["creators"]],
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
    (source,) = client.get("/sources").json()["items"]
    # Newest first: the one run for both files offered again, then the two imports.
    assert [r["counts"]["new"] for r in source["recent_runs"]] == [0, 1, 7]
    assert source["last_run"]["counts"] == {"new": 0, "already_imported": 2}


def test_a_known_file_beside_a_grown_one_does_not_hide_what_the_grown_one_added(
    client, capsys, tmp_path
):
    folder = tmp_path / "export"
    shutil.copytree(FIXTURES, folder)
    run(folder, capsys)
    audio = folder / "Streaming_History_Audio_2026_0.json"
    records = json.loads(audio.read_text())
    write(audio, [*records, {**records[0], "ts": "2026-03-20T10:00:00Z"}, "not an object"])
    _, out, _ = run(folder, capsys)
    assert out.endswith("Streaming_History_Video_2026.json: already imported\n")
    (source,) = client.get("/sources").json()["items"]
    assert len(source["recent_runs"]) == 3
    assert (source["last_run"]["outcome"], source["last_run"]["counts"]["new"]) == ("partial", 1)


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
    assert not any("ip_addr" in str(raw) or "203.0.113" in json.dumps(raw) for raw in raws)
    assert all(raw["conn_country"] == "SE" for raw in raws)
    assert {raw["offline_timestamp"] for raw in raws} == {0, 1772359200, 1772524800000}


@pytest.mark.parametrize(
    "bad",
    [
        {**GOOD, "ts": "yesterday"},
        {**GOOD, "ts": 1772359200},
        {**GOOD, "ts": "2026-03-05T10:00:00"},
        {**GOOD, "ts": "0001-01-01T00:00:00Z", "ms_played": 1000},
        {**GOOD, "ms_played": -1},
        {**GOOD, "ms_played": 10**30},
        {**GOOD, "ms_played": True},
        {**GOOD, "ms_played": 1.5},
        {**GOOD, "master_metadata_track_name": 7},
        {**GOOD, "master_metadata_track_name": "Nul\x00Song"},
        "not an object",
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
    ("record", "named"),
    [
        ({**GOOD, "spotify_track_uri": "spotify:local:a:b:c"}, "-"),
        (
            {k: v for k, v in GOOD.items() if k != "master_metadata_track_name"},
            "spotify:track:G0odTrack1",
        ),
    ],
)
def test_a_play_without_a_usable_item_is_stored_with_none_and_its_own_key(
    session_factory, capsys, tmp_path, record, named
):
    assert run(write(tmp_path / "x.json", [record]), capsys)[0] == 0
    assert counts(session_factory) == (1, 1, 0)
    with session_factory() as s:
        key = s.scalar(select(Observation.record_key))
    assert key == f"spotify-export:{named}@2026-03-05T10:00:00Z/5000"


def test_an_untitled_play_of_a_track_the_log_has_is_that_track(session_factory, capsys, tmp_path):
    untitled = {**GOOD, "ts": "2026-03-05T11:00:00Z", "master_metadata_track_name": None}
    assert run(write(tmp_path / "x.json", [GOOD, untitled]), capsys)[0] == 0
    assert counts(session_factory) == (2, 2, 1)
    with session_factory() as s:
        assert None not in s.scalars(select(Event.item_id)).all()


def test_every_play_that_ended_in_one_second_is_stored_and_a_later_export_adds_none(
    session_factory, capsys, tmp_path
):
    # One song looped offline and reported at once, a click away from it, and one row twice.
    loops = [{**GOOD, "offline": True, "offline_timestamp": 1772359200 + 5 * n} for n in range(3)]
    rows = [*loops, {**GOOD, "ms_played": 0}, loops[1]]
    _, out, _ = run(write(tmp_path / "first.json", rows), capsys)
    assert "ok; new 4, repeated 1\n" in out
    # Another order, another way to write the instant, and the stamp in its other unit.
    later = [{**row, "ts": "2026-03-05T11:00:00.000+01:00"} for row in reversed(rows)]
    for row in later:
        row["offline_timestamp"] = row.get("offline_timestamp", 0) * 1000
    _, out, _ = run(write(tmp_path / "second.json", later), capsys)
    assert "ok; duplicate 4, repeated 1\n" in out
    assert counts(session_factory) == (4, 4, 1)


@pytest.mark.parametrize(
    ("offline", "stamp", "start"),
    [
        (True, 1772359200, "2026-03-01T10:00:00"),
        (True, 1772704795, "2026-03-05T09:59:55"),
        (True, 1772704795999, "2026-03-05T09:59:55"),
        (True, 1772704796, None),
        (True, 946684800, None),
        (True, 0, None),
        (True, None, None),
        (True, "1772359200", None),
        (False, 1772359200, None),
    ],
)
def test_an_offline_play_starts_when_its_device_says_and_has_no_seen_end(offline, stamp, start):
    draft = parse_record({**GOOD, "offline": offline, "offline_timestamp": stamp})
    ts = dt.datetime(2026, 3, 5, 10, 0, tzinfo=dt.UTC)
    heard = start and dt.datetime.fromisoformat(f"{start}+00:00")
    expected = (heard, None) if heard else (ts - dt.timedelta(seconds=5), ts)
    assert (draft.started_at, draft.ended_at) == expected


def test_a_play_with_no_uri_keeps_its_key_when_spotify_changes_the_records_other_fields(
    session_factory, capsys, tmp_path
):
    bare = {"ts": GOOD["ts"], "ms_played": 5000, "platform": "iOS", "offline_timestamp": 1772359200}
    later = {**bare, "offline_timestamp": 1772359200000, "username": "someone", "skipped": None}
    run(write(tmp_path / "first.json", [bare]), capsys)
    _, out, _ = run(write(tmp_path / "second.json", [later]), capsys)
    assert "ok; duplicate 1" in out
    assert counts(session_factory) == (1, 1, 0)


def test_a_scrobble_of_an_exported_track_finds_its_item(session_factory, capsys):
    run(FIXTURES, capsys)
    before = counts(session_factory)
    with session_factory() as s:
        refs = {(r.namespace, r.value) for r in s.scalars(select(CreatorRef))}
    assert refs == {
        ("spotify:artist-name", "test artist one"),
        ("spotify:artist-name", "test artist two"),
        ("spotify:artist-name", "test artist three"),
        ("spotify:show-name", "invented show"),
        ("spotify:show-name", "invented book"),
    }
    live(session_factory, LASTFM, ("Alpha Song", 0))
    assert counts(session_factory) == (before[0] + 1, before[1] + 1, before[2])


@pytest.mark.parametrize("sources", [(POLLER,), (LASTFM,), (POLLER, LASTFM)])
def test_a_live_play_an_export_covers_and_does_not_hold_goes_with_its_item(
    session_factory, capsys, tmp_path, sources
):
    for source in sources:
        plays = ("Before", -1), ("Held", 0), ("Held", 30), ("Copy", 60), ("After", 61)
        live(session_factory, source, *plays)
    write(tmp_path / "Streaming_History_Audio_0.json", exported(("Held", 0), ("Last", 60)))
    status, out, _ = run(tmp_path, capsys)
    assert (status, "Deleted 2 live play(s)" in out) == (0, True)
    stay = {(title, source) for title in ("Before", "After") for source in sources}
    left = {("Held", EXPORT), ("Last", EXPORT)} | stay
    assert held(session_factory) == left
    # Four plays; until an export names a track, each live source has an item of its own for it.
    assert counts(session_factory) == (4, len(left), len(left))


@pytest.mark.parametrize("audio", [[], [("Early", 0), ("Song", 8)]])
def test_the_video_file_never_says_what_time_is_covered(session_factory, capsys, tmp_path, audio):
    live(session_factory, POLLER, ("Heard", 30))
    clips = exported(("Clip", -900), ("Clip", 900))
    write(tmp_path / "Streaming_History_Video_0.json", clips)
    if audio:
        write(tmp_path / "Streaming_History_Audio_0.json", exported(*audio))
    status, out, _ = run(tmp_path, capsys)
    assert (status, "Deleted" in out) == (0, False)
    assert ("Heard", POLLER) in held(session_factory)


@pytest.mark.parametrize(("damaged", "status"), [({}, 1), ([{"ts": "no time"}], 0)])
def test_no_live_play_goes_until_every_record_is_in_and_then_the_whole_time_counts(
    session_factory, capsys, tmp_path, damaged, status
):
    live(session_factory, POLLER, ("CopyInFirst", 5), ("InSecond", 40), ("CopyInSecond", 50))
    write(tmp_path / "Streaming_History_Audio_0.json", exported(("One", 0), ("Two", 20)))
    second = write(tmp_path / "Streaming_History_Audio_1.json", damaged)
    assert run(tmp_path, capsys)[0] == status
    stay = {title for title, source in held(session_factory) if source == POLLER}
    assert stay == {"CopyInFirst", "InSecond", "CopyInSecond"}

    write(second, exported(("InSecond", 40), ("Last", 60)))
    status, out, _ = run(tmp_path, capsys)
    assert (status, "Deleted 2 live play(s)" in out) == (0, True)
    assert {source for _, source in held(session_factory)} == {EXPORT}


def test_no_live_play_is_deleted_while_a_run_stores_a_batch(engine, session_factory, session):
    if engine.dialect.name != "postgresql":
        pytest.skip("advisory locks are Postgres only")
    live(session_factory, POLLER, ("Copy", 9))
    with session_factory() as storing:
        lock_service(storing, "spotify")
        session.execute(text("SET LOCAL lock_timeout = '300ms'"))
        with pytest.raises(OperationalError):
            delete_unexported(session, service="spotify", first=at(0), last=at(60))
    session.rollback()
    assert held(session_factory) == {("Copy", POLLER)}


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


def test_a_damaged_member_of_the_zip_fails_alone_and_a_good_copy_is_still_stored(
    client, session_factory, capsys, tmp_path
):
    target = tmp_path / "export.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_STORED) as archive:
        for n in range(3):
            play = {**GOOD, "ts": f"2026-03-05T1{n}:00:00Z", "platform": f"player-{n}"}
            archive.writestr(f"Streaming_History_Audio_{n}.json", json.dumps([play]))
    good = target.read_bytes()
    target.write_bytes(good.replace(b"player-0", b"damage-0"))
    status, out, err = run(target, capsys)
    assert status == 1
    assert "Streaming_History_Audio_0.json: failed (BadZipFile)" in err
    assert out.count("ok; new 1") == 2
    assert counts(session_factory)[0] == 2
    (source,) = client.get("/sources").json()["items"]
    runs = [(r["outcome"], r["error"], r["counts"].get("new")) for r in source["recent_runs"]]
    failed = ("failed", "Streaming_History_Audio_0.json: BadZipFile", None)
    assert runs == [("ok", None, 1), ("ok", None, 1), failed]
    assert source["recent_runs"][-1]["finished_at"]

    target.write_bytes(good)
    assert "Streaming_History_Audio_0.json: ok; new 1" in run(target, capsys)[1]
    assert counts(session_factory)[0] == 3


# Bytes of the zip's table of contents: an entry's signature, and the version needed to read it.
@pytest.mark.parametrize(("at", "why"), [(2, "BadZipFile"), (6, "NotImplementedError")])
def test_a_zip_that_cannot_be_opened_leaves_a_failed_run(
    client, monkeypatch, capsys, tmp_path, at, why
):
    target = tmp_path / "export.zip"
    with zipfile.ZipFile(target, "w") as archive:
        archive.writestr("Streaming_History_Audio_0.json", json.dumps([GOOD]))
    damaged = bytearray(target.read_bytes())
    damaged[damaged.index(b"PK\x01\x02") + at] = 0xFF
    target.write_bytes(damaged)
    assert run(target, capsys) == (1, "", f"export.zip: failed ({why})\n")
    (source,) = client.get("/sources").json()["items"]
    assert source["last_run"]["error"] == f"export.zip: {why}"

    monkeypatch.setattr(settings, "owner_id", None)
    status, _, err = run(target, capsys)
    assert (status, err.count("\n")) == (1, 1) and "CONSTELLATE_OWNER_ID" in err


@pytest.mark.parametrize("cap", [files.MAX_FILE_BYTES, 1], ids=["readable", "unreadable"])
def test_an_unset_owner_is_named_as_the_reason(monkeypatch, session_factory, capsys, cap):
    monkeypatch.setattr(settings, "owner_id", None)
    monkeypatch.setattr(files, "MAX_FILE_BYTES", cap)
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
    monkeypatch.setattr(files, "MAX_FILE_BYTES", 50)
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
    batches = list(SpotifyExportFile(json.dumps(shuffled).encode()).fetch())
    assert [len(b.drafts) for b in batches] == [BATCH_SIZE, BATCH_SIZE, 3]
    assert [b.rejected for b in batches] == [2, 0, 0]
    starts = [d.started_at for b in batches for d in b.drafts]
    assert starts == sorted(starts) and len(set(starts)) == len(plays)


def test_a_file_with_no_records_still_yields_a_run():
    batches = list(SpotifyExportFile(b"[]").fetch())
    assert [(len(b.drafts), b.rejected, b.cursor) for b in batches] == [(0, 0, None)]
