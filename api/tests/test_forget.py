"""Deleting all that Last.fm brought: the command, and the service behind it."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic import SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError

from constellate import forget
from constellate.config import settings
from constellate.domain.draft import Batch, CreatorHint, DraftEvent, ItemHint, Ref
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.models import Base, Event, Item, ItemRef, Observation, Source
from constellate.repos.events import lock_service
from constellate.services.ingest import ingest
from constellate.services.retention import forget_lastfm
from constellate.sources.lastfm_scrobbles import parse_scrobble
from constellate.sources.spotify_export import SpotifyExportFile
from factories import OWNER


@pytest.fixture(autouse=True)
def _wired(monkeypatch, session_factory):
    monkeypatch.setattr(settings, "owner_id", OWNER)
    monkeypatch.setattr(settings, "lastfm_api_key", None)
    monkeypatch.setattr(forget, "SessionLocal", session_factory)


def at(minute) -> datetime:
    return datetime(2026, 12, 1, 12, tzinfo=UTC) + timedelta(minutes=minute)


def live(source, *drafts):
    return SimpleNamespace(key=source, service="spotify", fetch=lambda cursor: [Batch(drafts)])


def scrobbles(*plays):
    """These (title, minute) plays as Last.fm has them, read by the real parser."""
    rows = [
        {
            "artist": {"#text": "Invented Band"},
            "name": title,
            "date": {"uts": str(int(at(minute).timestamp()))},
        }
        for title, minute in plays
    ]
    return live("lastfm-scrobbles", *map(parse_scrobble, rows))


def seen_starting(title, minute):
    """A play the poller saw start and could not measure."""
    band = CreatorHint("Invented Band", CreatorKind.ARTIST, CreatorRole.ARTIST, 0)
    draft = DraftEvent(
        source="spotify-poller",
        record_key=f"poller:{title}@{minute}",
        item_ref=Ref("spotify:track", "polled"),
        item_hint=ItemHint(ItemKind.TRACK, title, {}, (band,)),
        started_at=at(minute),
        duration_ms=None,
        duration_basis=DurationBasis.START_ONLY,
        raw={},
    )
    return live("spotify-poller", draft)


def held(s) -> list[tuple[str, str]]:
    """Every observation as its event's title and its source, oldest event first."""
    rows = s.execute(
        select(Item.title, Source.key)
        .select_from(Observation)
        .join(Event, Event.id == Observation.event_id)
        .join(Item, Item.id == Event.item_id)
        .join(Source, Source.id == Observation.source_id)
        .order_by(Event.started_at)
    )
    return [(title, key) for title, key in rows]


def test_a_play_the_poller_saw_too_stays_as_the_poller_saw_it(session):
    ingest(session, scrobbles(("Shared", 0)))
    ingest(session, seen_starting("Shared", 0))
    assert session.scalars(select(Event)).one().duration_basis is DurationBasis.TO_END
    assert forget_lastfm(session) == 1
    session.expire_all()
    assert session.scalars(select(Event)).one().duration_basis is DurationBasis.START_ONLY
    assert held(session) == [("Shared", "spotify-poller")]
    assert session.scalar(select(func.count()).select_from(Item)) == 1


def test_nothing_is_deleted_while_a_run_stores_a_batch(engine, session_factory, session):
    if engine.dialect.name != "postgresql":
        pytest.skip("advisory locks are Postgres only")
    ingest(session, scrobbles(("One", 0)))
    with session_factory() as storing:
        lock_service(storing, "spotify")
        session.execute(text("SET LOCAL lock_timeout = '300ms'"))
        with pytest.raises(OperationalError):
            forget_lastfm(session)
    session.rollback()
    assert len(held(session)) == 1


def test_a_log_of_scrobbles_alone_is_empty_once_they_are_forgotten(session):
    ingest(session, scrobbles(("One", 0), ("Two", 10), ("One", 20)))
    assert forget_lastfm(session) == 3
    left = {
        table.name: session.scalar(select(func.count()).select_from(table))
        for table in Base.metadata.sorted_tables
    }
    assert set(left.values()) == {0}, left
    assert forget_lastfm(session) == 0


def test_an_exported_item_loses_only_the_name_last_fm_gave_it(session):
    record = {
        "ts": at(3).isoformat(),
        "ms_played": 180_000,
        "spotify_track_uri": "spotify:track:Known",
        "master_metadata_track_name": "Known",
        "master_metadata_album_artist_name": "Invented Band",
    }
    ingest(session, SpotifyExportFile(json.dumps([record]).encode()))
    ingest(session, scrobbles(("Known", 100)))
    assert forget_lastfm(session) == 1
    assert held(session) == [("Known", "spotify-export")]
    refs = session.execute(select(ItemRef.namespace, ItemRef.value))
    assert [tuple(ref) for ref in refs] == [("spotify:track", "Known")]


def test_the_command_refuses_while_the_next_poll_would_bring_them_back(
    session, monkeypatch, capsys
):
    ingest(session, scrobbles(("One", 0)))
    monkeypatch.setattr(settings, "lastfm_api_key", SecretStr("still-set"))
    assert forget.main(["lastfm-scrobbles"]) == 1
    assert "CONSTELLATE_LASTFM_API_KEY" in capsys.readouterr().err
    assert len(held(session)) == 1

    monkeypatch.setattr(settings, "lastfm_api_key", None)
    assert forget.main(["lastfm-scrobbles"]) == 0
    assert "Deleted 1 scrobble(s)" in capsys.readouterr().out
    assert held(session) == []


def test_the_command_deletes_nothing_it_was_not_told_to(session):
    ingest(session, scrobbles(("One", 0)))
    with pytest.raises(SystemExit) as refused:
        forget.main([])
    assert refused.value.code == 2
    assert len(held(session)) == 1
