import datetime as dt
import json
from pathlib import Path

import pytest
from sqlalchemy import text

from constellate import export as command
from constellate.config import settings
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.importers import spotify_export as importer
from constellate.models import CatalogueCache, Event, Observation
from constellate.models.cache import CacheStatus
from constellate.repos.events import events_recorded_by
from factories import (
    OWNER,
    T0,
    make_creator,
    make_event,
    make_item,
    make_link,
    make_observation,
    make_ref,
    make_run,
    make_source,
)
from test_spotify_export import FIXTURES, PLAYS, TOTAL_MS


@pytest.fixture(autouse=True)
def _store(monkeypatch, session_factory):
    monkeypatch.setattr(settings, "owner_id", OWNER)
    for module in (command, importer):
        monkeypatch.setattr(module, "SessionLocal", session_factory)
    monkeypatch.setattr(importer, "configure_logging", lambda: None)  # once per process


def export(path, capsys) -> tuple[int, str, str]:
    status = command.main([str(path)])
    out = capsys.readouterr()
    return status, out.out, out.err


def lines_of(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_bytes().decode("utf-8").split("\n")[:-1]]


def observe(session, event, source, **over):
    """One observation of the event by the source, on a run of its own."""
    run = make_run(session, source_id=source.id)
    return make_observation(
        session,
        event_id=event.id,
        source_id=source.id,
        ingest_run_id=run.id,
        started_at=event.started_at,
        **over,
    )


def test_the_spotify_export_comes_back_whole_and_in_order(tmp_path, capsys):
    importer.main([str(FIXTURES)])
    capsys.readouterr()
    out = tmp_path / "log.jsonl"
    status, said, _ = export(out, capsys)
    assert (status, said) == (0, f"Wrote 8 plays to {out}\n")

    events = lines_of(out)
    shown = [
        (
            e["started_at"],
            e["item"] and e["item"]["kind"],
            e["item"] and e["item"]["title"],
            e["item"] and [(c["name"], c["kind"], c["role"]) for c in e["item"]["creators"]],
        )
        for e in events
    ]
    assert shown == PLAYS[::-1]
    assert sum(e["duration_ms"] or 0 for e in events) == TOTAL_MS
    assert all(len(e["observations"]) == 1 for e in events)

    records = []
    for name in ("Streaming_History_Audio_2026_0.json", "Streaming_History_Video_2026.json"):
        for record in json.loads((FIXTURES / name).read_text()):
            records.append({k: v for k, v in record.items() if not k.startswith("ip_addr")})
    raws = [o["raw"] for e in events for o in e["observations"]]
    key = lambda record: json.dumps(record, sort_keys=True)  # noqa: E731
    assert sorted(raws, key=key) == sorted(records, key=key)
    assert {o["source"] for e in events for o in e["observations"]} == {"spotify-export"}


def test_live_observations_and_catalogue_facts_are_left_out(session, tmp_path, capsys):
    lastfm = make_source(session, key="lastfm-scrobbles")
    poller = make_source(session, key="spotify-poller")
    takeout = make_source(session, key="youtube-takeout")
    observe(session, make_event(session), lastfm)
    observe(session, make_event(session), poller)
    mixed = make_event(session, started_at=T0 + dt.timedelta(minutes=1))
    observe(session, mixed, takeout, record_key="own")
    # No ingest leaves a live observation beside an own one on an event; only the query
    # guarantees the export never shows it.
    observe(session, mixed, lastfm, record_key="live", raw={"seen": "LIVE-RAW"})
    ref = make_ref(session)
    session.add(
        CatalogueCache(
            item_ref_id=ref.id,
            source_id=takeout.id,
            fetched_at=T0,
            status=CacheStatus.FOUND,
            length_ms=1,
            payload={"fact": "CATALOGUE-FACT"},
        )
    )
    session.commit()

    out = tmp_path / "log.jsonl"
    assert export(out, capsys)[:2] == (0, f"Wrote 1 plays to {out}\n")
    (event,) = lines_of(out)
    assert [(o["source"], o["record_key"]) for o in event["observations"]] == [
        ("youtube-takeout", "own")
    ]
    written = out.read_text("utf-8")
    assert "LIVE-RAW" not in written and "CATALOGUE-FACT" not in written


def test_text_and_instants_survive_one_line_per_event_with_lf_ends(session, tmp_path, capsys):
    title = 'He said "hi"\nthen \\ left: \u00e5\u00e4\u00f6 \u65e5\u672c\u8a9e \U0001f600'
    item = make_item(
        session, kind=ItemKind.VIDEO, title=title, detail={"album": "\u00c6ther\nlines"}
    )
    creator = make_creator(session, kind=CreatorKind.CHANNEL, name='Bj\u00f6rk "B"')
    make_link(session, item_id=item.id, creator_id=creator.id, role=CreatorRole.CHANNEL)
    ref = make_ref(session, item_id=item.id, namespace="youtube:video", value="v1")
    source = make_source(session, key="youtube-takeout")
    for n in range(2):
        at = T0 + dt.timedelta(seconds=n, microseconds=123456 if n else 0)
        event = make_event(session, service="youtube", item_id=item.id, started_at=at)
        observe(
            session,
            event,
            source,
            record_key=f"key-{n}",
            item_ref_id=ref.id,
            ended_at=at + dt.timedelta(seconds=2),
            duration_ms=2000,
            raw={"t": title},
        )
    session.commit()

    out = tmp_path / "log.jsonl"
    export(out, capsys)
    data = out.read_bytes()
    assert b"\r" not in data and data.count(b"\n") == 2 and data.endswith(b"\n")
    assert b"\\u" not in data and "\U0001f600".encode() in data
    first, second = lines_of(out)
    assert first["started_at"] == "2026-01-01T12:00:00Z"
    # The whole line, so a field the format promises cannot go missing unnoticed.
    assert second == {
        "id": str(event.id),
        "service": "youtube",
        "started_at": "2026-01-01T12:00:01.123456Z",
        "duration_ms": 1000,
        "duration_basis": "measured",
        "item": {
            "id": str(item.id),
            "kind": "video",
            "title": title,
            "detail": {"album": "\u00c6ther\nlines"},
            "creators": [
                {"id": str(creator.id), "kind": "channel", "name": creator.name, "role": "channel"}
            ],
        },
        "observations": [
            {
                "source": "youtube-takeout",
                "record_key": "key-1",
                "item_ref": {"namespace": "youtube:video", "value": "v1"},
                "started_at": "2026-01-01T12:00:01.123456Z",
                "ended_at": "2026-01-01T12:00:03.123456Z",
                "duration_ms": 2000,
                "duration_basis": "measured",
                "raw": {"t": title},
            }
        ],
    }


def test_an_empty_log_writes_an_empty_file(tmp_path, capsys):
    out = tmp_path / "log.jsonl"
    assert export(out, capsys)[:2] == (0, f"Wrote 0 plays to {out}\n")
    assert out.read_bytes() == b""


def test_more_events_than_one_chunk_come_out_whole_and_in_order(session, tmp_path, capsys):
    source = make_source(session, key="youtube-takeout")
    run = make_run(session, source_id=source.id)
    events = [
        Event(
            owner_id=OWNER,
            service="youtube",
            started_at=T0 + dt.timedelta(seconds=n),
            duration_ms=None,
            duration_basis=DurationBasis.START_ONLY,
        )
        for n in range(501)
    ][::-1]
    session.add_all(events)
    session.flush()
    session.add_all(
        Observation(
            owner_id=OWNER,
            event_id=e.id,
            source_id=source.id,
            ingest_run_id=run.id,
            record_key=f"k{n}",
            started_at=e.started_at,
            duration_ms=None,
            duration_basis=DurationBasis.START_ONLY,
            raw={},
        )
        for n, e in enumerate(events)
    )
    session.commit()

    out = tmp_path / "log.jsonl"
    assert export(out, capsys)[1] == f"Wrote 501 plays to {out}\n"
    assert [e["started_at"] for e in lines_of(out)] == sorted(
        e["started_at"] for e in lines_of(out)
    )
    assert {e["id"] for e in lines_of(out)} == {str(e.id) for e in events}


def test_an_existing_file_is_not_touched(tmp_path, capsys):
    out = tmp_path / "log.jsonl"
    out.write_text("the long-lived copy")
    status, said, err = export(out, capsys)
    assert (status, said) == (1, "")
    assert err
    assert out.read_text() == "the long-lived copy"
    assert not (tmp_path / "log.jsonl.part").exists()


def test_a_missing_folder_is_refused(tmp_path, capsys):
    status, _, err = export(tmp_path / "nowhere" / "log.jsonl", capsys)
    assert (status, bool(err)) == (1, True)


def test_an_old_part_file_is_overwritten(tmp_path, capsys):
    (tmp_path / "log.jsonl.part").write_text("left by a crash")
    out = tmp_path / "log.jsonl"
    assert export(out, capsys)[0] == 0
    assert out.read_bytes() == b""
    assert not (tmp_path / "log.jsonl.part").exists()


def test_a_failure_midway_leaves_neither_the_file_nor_its_part(monkeypatch, tmp_path, capsys):
    def breaks(session):
        yield {"id": "one"}
        raise RuntimeError("boom")

    monkeypatch.setattr(command, "exported_events", breaks)
    out = tmp_path / "log.jsonl"
    with pytest.raises(RuntimeError, match="boom"):
        command.main([str(out)])
    assert list(tmp_path.iterdir()) == []


def test_events_are_read_in_a_serializable_snapshot(engine, session, session_factory):
    if engine.dialect.name != "postgresql":
        pytest.skip("isolation levels are asserted on Postgres only")
    observe(session, make_event(session), make_source(session, key="youtube-takeout"))
    session.commit()
    with session_factory() as reader:
        events = events_recorded_by(reader, ["youtube-takeout"])
        next(events)
        assert reader.execute(text("SHOW transaction_isolation")).scalar() == "serializable"
