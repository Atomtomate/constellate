"""The ingestion service: one persist path, ADR-0003's batch, run bookkeeping."""

import itertools
import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text

from constellate.config import settings
from constellate.domain.draft import Batch, Catalogue, CreatorHint, DraftEvent, ItemHint, Ref
from constellate.domain.matching import name_key
from constellate.domain.vocab import CreatorKind, CreatorRole, DurationBasis, ItemKind
from constellate.models import (
    CacheStatus,
    CatalogueCache,
    Creator,
    Event,
    IngestRun,
    Item,
    ItemCreator,
    ItemRef,
    Observation,
    RunOutcome,
    Source,
)
from constellate.repos import events as events_repo
from constellate.repos.events import lock_service
from constellate.services.ingest import ingest, record_reoffer
from constellate.sources.spotify_export import SpotifyExportFile
from constellate.sources.youtube_takeout import YoutubeTakeoutFile
from factories import OWNER, make_source

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
DAY = 86_400


def at(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)


class FakeAdapter:
    """An adapter over a fixed list of batches; counts how often it is asked to fetch."""

    def __init__(self, key, *batches, service="spotify"):
        self.key = key
        self.service = service
        self.batches = batches
        self.fetched = 0
        self.cursors = []

    def fetch(self, cursor=None):
        self.fetched += 1
        self.cursors.append(cursor)
        yield from self.batches


@pytest.fixture(autouse=True)
def owner(monkeypatch):
    monkeypatch.setattr(settings, "owner_id", OWNER)


def hint(title="Song", role=CreatorRole.ALBUM_ARTIST, album="LP"):
    band = CreatorHint("Band", CreatorKind.ARTIST, role, 0, Ref("artist-name", "band"))
    return ItemHint(ItemKind.TRACK, title, {"album": album}, (band,))


def export(key, start, ms=200_000, title="Song", uri="t1", **over):
    """The export's record of a play: it ends at ``ts``, and the start is derived."""
    values = dict(
        source="spotify-export",
        record_key=f"export:{key}",
        item_ref=Ref("spotify:track", uri),
        item_hint=hint(title),
        started_at=at(start),
        duration_ms=ms,
        duration_basis=DurationBasis.MEASURED,
        raw={"key": key},
        ended_at=at(start) + timedelta(milliseconds=ms),
    )
    return DraftEvent(**{**values, **over})


def poller(key, start, ms=199_000, title="Song", uri="t1", **over):
    values = dict(
        source="spotify-poller",
        record_key=f"poller:{key}",
        item_ref=Ref("spotify:track", uri),
        item_hint=hint(title),
        started_at=at(start),
        duration_ms=ms,
        duration_basis=DurationBasis.MEASURED,
        raw={"key": key},
        ended_at=at(start) + timedelta(milliseconds=ms),
    )
    return DraftEvent(**{**values, **over})


def scrobble(key, start, title="Song", **over):
    values = dict(
        source="lastfm-scrobbles",
        record_key=f"lastfm:{key}",
        item_ref=Ref("lastfm:track", f"band|{name_key(title)}"),
        item_hint=hint(title, role=CreatorRole.ARTIST),
        started_at=at(start),
        duration_ms=None,
        duration_basis=DurationBasis.TO_END,
        raw={"key": key},
    )
    return DraftEvent(**{**values, **over})


def adapter_of(draft, *more, **batch):
    """An adapter named for the first draft's source, yielding all the drafts as one batch."""
    return FakeAdapter(draft.source, Batch((draft, *more), **batch))


def all_of(session, model):
    return list(session.scalars(select(model)))


def sources_on(session):
    """Each event's observation sources, as a list of sets."""
    result = []
    for event in all_of(session, Event):
        keys = session.scalars(
            select(Source.key)
            .join(Observation, Observation.source_id == Source.id)
            .where(Observation.event_id == event.id)
        )
        result.append(set(keys))
    return result


def test_a_whole_run_twice_adds_nothing(session):
    batches = (
        Batch((export("a", 0), export("b", 1000))),
        Batch((export("c", 2000),)),
    )
    first = ingest(session, FakeAdapter("spotify-export", *batches))
    second = ingest(session, FakeAdapter("spotify-export", *batches))
    assert first.counts["new"] == 3
    assert (second.counts["new"], second.counts["duplicate"]) == (0, 3)
    assert len(all_of(session, Observation)) == 3
    assert len(all_of(session, Event)) == 3


def counted(summary) -> dict:
    return {name: count for name, count in summary.counts.items() if count}


def test_a_key_given_twice_in_one_run_is_one_observation_and_no_duplicate(session):
    batches = (Batch((export("a", 0), export("a", 0))), Batch((export("a", 0),)))
    first = ingest(session, FakeAdapter("spotify-export", *batches))
    again = ingest(session, FakeAdapter("spotify-export", *batches))
    assert counted(first) == {"new": 1, "repeated": 2}
    assert counted(again) == {"duplicate": 1, "repeated": 2}
    assert len(all_of(session, Observation)) == 1


UNTITLED = {"ts": "2026-03-05T10:00:00Z", "ms_played": 5000, "spotify_track_uri": "spotify:track:T"}
SONG = {**UNTITLED, "master_metadata_track_name": "Song"}
OFFLINE = {**SONG, "offline": True, "offline_timestamp": 1772359200999}
VIDEO = {
    "time": "2026-03-05T10:00:00.123Z",
    "title": "Watched Video",
    "titleUrl": "https://www.youtube.com/watch?v=-DashVideo1",
    "activityControls": ["YouTube watch history"],
}
REMOVED = {"titleUrl": None, "title": "Watched a video that has been removed"}


@pytest.mark.parametrize("lost", [True, False])
@pytest.mark.parametrize(
    ("adapter", "whole", "without"),
    [
        (SpotifyExportFile, SONG, {"spotify_track_uri": None}),
        (SpotifyExportFile, UNTITLED, {"spotify_track_uri": None}),
        (SpotifyExportFile, OFFLINE, {"spotify_track_uri": None, "offline_timestamp": 1772359200}),
        (YoutubeTakeoutFile, VIDEO, REMOVED),
    ],
)
def test_a_record_that_gains_or_loses_its_identifier_is_not_stored_again(
    session, adapter, whole, without, lost
):
    rows = [whole, {**whole, **without}][:: 1 if lost else -1]
    first, then, again = (
        counted(ingest(session, adapter(json.dumps([row]).encode()))) for row in (*rows, rows[0])
    )
    assert (first, again) == ({"new": 1}, {"duplicate": 1})
    assert then == ({"duplicate": 1} if lost else {"named_later": 1})
    assert len(all_of(session, Event)) == 1


@pytest.mark.parametrize(("first", "later"), [("-UU", "UUU"), ("UUU", "-UU"), ("--", "U-")])
def test_a_loop_is_stored_once_when_one_of_its_rows_gains_or_loses_its_identifier(
    session, first, later
):
    # One song looped offline: a row marked U has its URI, and each change moves others' places.
    row = {"U": OFFLINE, "-": {**OFFLINE, "spotify_track_uri": None}}
    stamps = [1772359200 + 200 * n for n in range(len(first))]
    for delivery in (first, later, first):
        rows = [{**row[u], "offline_timestamp": t} for u, t in zip(delivery, stamps, strict=True)]
        ingest(session, SpotifyExportFile(json.dumps(rows).encode()))
        starts = sorted(event.started_at for event in all_of(session, Event))
        assert starts == [datetime.fromtimestamp(stamp, UTC) for stamp in stamps]


def test_a_stored_nameless_play_answers_for_one_draft_and_never_while_it_still_comes(session):
    bare = {"item_ref": None, "item_hint": None}
    nameless, shorter = export("-@0", 0, **bare), export("-@0/short", 0, ms=1000, **bare)
    a, b, c, d, e = (export(name, 0, title=name, uri=name) for name in "abcde")
    before = export("before", -1000, title="before", uri="before")
    ingest(session, adapter_of(poller("-@0", 0, ms=200_000, **bare)))
    first = ingest(session, adapter_of(nameless, shorter, a))
    still = ingest(session, adapter_of(b, nameless, a))
    gone = ingest(session, FakeAdapter("spotify-export", Batch((before, a, c, d)), Batch((b, e))))
    assert counted(first) == {"new": 3, "unmatched_live": 1}
    assert counted(still) == {"new": 1, "duplicate": 2, "unmatched_live": 1}
    assert counted(gone) == {"new": 3, "duplicate": 2, "named_later": 1, "unmatched_live": 1}
    assert "export:c" not in {o.record_key for o in all_of(session, Observation)}


def test_an_export_reads_only_the_events_another_stream_recorded(session, monkeypatch):
    read, real = [], events_repo.events_in_span
    monkeypatch.setattr(
        events_repo, "events_in_span", lambda *a, **k: read.append(real(*a, **k)) or read[-1]
    )
    ingest(session, adapter_of(*(export(n, n * DAY, uri=f"t{n}") for n in range(1, 5))))
    ingest(session, adapter_of(poller("p", 2.5 * DAY)))
    ingest(session, adapter_of(export("first", 0, uri="t0"), export("last", 9 * DAY, uri="t9")))
    assert [len(found) for found in read] == [0, 0, 1]


@pytest.mark.parametrize("order", list(itertools.permutations(["export", "poller", "lastfm"])))
def test_one_play_seen_by_three_streams_is_one_event_whatever_the_order(session, order):
    drafts = {"export": export("a", 0), "poller": poller("a", 2), "lastfm": scrobble("a", 3)}
    for name in order:
        ingest(session, adapter_of(drafts[name]))
    (event,) = all_of(session, Event)
    item = session.get(Item, event.item_id)
    assert (item.title, event.started_at, event.duration_ms, event.duration_basis) == (
        "Song",
        at(0),
        200_000,
        DurationBasis.MEASURED,
    )
    assert sources_on(session) == [{"spotify-export"}]
    assert len(all_of(session, Item)) == 1


def test_two_back_to_back_plays_of_one_track_stay_two_events(session):
    # 60 s plays: the poller's ends are 60 s apart, inside the 2 x 30 s + 1 min window, so only
    # the in-order pairing keeps the k-th poller play on the k-th export play.
    live = adapter_of(poller("a", 0, ms=60_000), poller("b", 60, ms=60_000))
    ingest(session, live)
    ingest(session, adapter_of(export("a", 0, ms=60_000), export("b", 60, ms=60_000)))
    events = sorted(all_of(session, Event), key=lambda e: e.started_at)
    assert [e.started_at for e in events] == [at(0), at(60)]
    assert sources_on(session) == [{"spotify-export"}, {"spotify-export"}]


def test_a_live_play_in_the_exports_span_that_nothing_matches_is_kept_and_counted(session):
    ingest(session, adapter_of(poller("lone", 1000)))
    summary = ingest(session, adapter_of(export("a", 0), export("b", 2000)))
    assert summary.counts["unmatched_live"] == 1
    assert len(all_of(session, Event)) == 3
    assert {o.record_key for o in all_of(session, Observation)} >= {"poller:lone"}


def test_a_stand_in_is_gone_after_the_export_and_the_next_scrobble_points_at_the_exports_item(
    session,
):
    ingest(session, adapter_of(scrobble("a", 3)))
    (stand_in,) = all_of(session, Item)
    ingest(session, adapter_of(export("a", 0)))
    (kept,) = all_of(session, Item)
    assert kept.id != stand_in.id
    ingest(session, adapter_of(scrobble("b", 5000)))
    assert [i.id for i in all_of(session, Item)] == [kept.id]
    named = session.scalar(select(ItemRef).where(ItemRef.namespace == "lastfm:track"))
    assert named.item_id == kept.id


@pytest.mark.parametrize("scrobbles_before_the_export", [0, 2])
def test_a_tracks_plays_share_the_exports_item_whichever_arrived_first(
    session, scrobbles_before_the_export
):
    scrobbles = [scrobble(day, day * DAY + 3) for day in (0, 40, 41)]
    n = scrobbles_before_the_export
    for draft in (*scrobbles[:n], export("a", 0), *scrobbles[n:]):
        ingest(session, adapter_of(draft))
    (item,) = all_of(session, Item)
    assert {e.item_id for e in all_of(session, Event)} == {item.id}
    assert len(all_of(session, Event)) == 3


def named_by(session, namespace="lastfm:track"):
    return session.scalar(select(ItemRef).where(ItemRef.namespace == namespace))


@pytest.mark.parametrize("seen_on", [0, 20])
def test_a_scrobbles_name_ref_stays_where_two_exported_items_share_the_name(session, seen_on):
    ingest(session, adapter_of(scrobble("a", seen_on * DAY + 3), scrobble("b", 40 * DAY)))
    ingest(session, adapter_of(export("a", 0, uri="t1"), export("b", 20 * DAY, uri="t2")))
    exported = {r.item_id for r in all_of(session, ItemRef) if r.namespace == "spotify:track"}
    assert len(exported) == 2
    assert named_by(session).item_id not in exported


def test_a_pollers_uri_never_moves_to_an_exported_item_of_the_same_name(session):
    ingest(session, adapter_of(poller("a", 2, uri="t2"), poller("b", 40 * DAY, uri="t2")))
    ingest(session, adapter_of(export("a", 0, uri="t1")))
    assert len(all_of(session, Item)) == 2
    assert len({r.item_id for r in all_of(session, ItemRef)}) == 2


@pytest.mark.parametrize("poller_saw_it", [False, True])
def test_a_name_ref_never_moves_to_an_item_the_export_names_otherwise(session, poller_saw_it):
    ingest(session, adapter_of(scrobble("a", 3)))
    if poller_saw_it:
        ingest(session, adapter_of(poller("a", 2)))
    ingest(session, adapter_of(export("a", 0, title="Song - Remaster")))
    ingest(session, adapter_of(scrobble("b", 40 * DAY)))
    assert named_by(session).item_id != named_by(session, "spotify:track").item_id


@pytest.mark.parametrize("poller_play_between", [False, True])
def test_a_scrobble_gets_the_exported_item_whatever_the_poller_has_seen(
    session, poller_play_between
):
    ingest(session, adapter_of(export("a", 0, uri="t1")))
    if poller_play_between:
        ingest(session, adapter_of(poller("b", 5000, uri="t2")))
    ingest(session, adapter_of(scrobble("c", 9000)))
    exported = named_by(session, "spotify:track")
    assert named_by(session).item_id == exported.item_id


def test_the_exports_credit_replaces_a_pollers_on_the_same_uri(session):
    featured = CreatorHint(
        "Band feat. X", CreatorKind.ARTIST, CreatorRole.ALBUM_ARTIST, 0, Ref("artist-name", "x")
    )
    stand_in = ItemHint(ItemKind.TRACK, "Song", {"album": "LP"}, (featured,))
    ingest(session, adapter_of(poller("a", 2, item_hint=stand_in)))
    ingest(session, adapter_of(export("a", 0)))
    credits = session.execute(
        select(ItemCreator.role, Creator.name).join(Creator, ItemCreator.creator_id == Creator.id)
    ).all()
    assert credits == [(CreatorRole.ALBUM_ARTIST, "Band")]


def test_an_export_credit_with_no_ref_leaves_the_pollers_credit_alone(session):
    ingest(session, adapter_of(poller("a", 2)))
    (before,) = all_of(session, Creator)
    nameless = CreatorHint("Band", CreatorKind.ARTIST, CreatorRole.ALBUM_ARTIST)
    stated = ItemHint(ItemKind.TRACK, "Song", {"album": "LP"}, (nameless,))
    ingest(session, adapter_of(export("a", 0, item_hint=stated)))
    assert [c.id for c in all_of(session, Creator)] == [before.id]


def test_a_live_draft_does_not_overwrite_the_exports_title(session):
    ingest(session, adapter_of(export("a", 0)))
    ingest(session, adapter_of(poller("b", 5000, title="Stand-in")))
    (item,) = all_of(session, Item)
    assert item.title == "Song"


def test_the_adapter_is_given_the_stored_cursor_and_a_batch_without_one_keeps_it(session):
    runs = [
        FakeAdapter("spotify-export", Batch((export(k, i * 1000),), cursor=c))
        for i, (k, c) in enumerate([("a", {"n": 1}), ("b", None), ("c", None)])
    ]
    for adapter in runs:
        ingest(session, adapter)
    assert [a.cursors for a in runs] == [[None], [{"n": 1}], [{"n": 1}]]
    assert session.scalar(select(Source.cursor)) == {"n": 1}


def test_a_scrobble_a_pause_before_the_exports_derived_start_is_refused(session):
    ingest(session, adapter_of(export("a", 0)))
    summary = ingest(session, adapter_of(scrobble("a", -240)))
    assert summary.counts["refused"] == 1
    assert len(all_of(session, Event)) == 1


def test_a_lastfm_run_counts_no_unmatched_live_plays(session):
    ingest(session, adapter_of(poller("a", 1000)))
    summary = ingest(session, adapter_of(scrobble("a", 0), scrobble("b", 2000)))
    assert summary.counts["unmatched_live"] == 0


def test_a_scrobble_two_exported_items_could_be_gets_an_item_of_its_own(session):
    ingest(session, adapter_of(export("a", 0, uri="t1"), export("b", 5000, uri="t2")))
    exported = {i.id for i in all_of(session, Item)}
    ingest(session, adapter_of(scrobble("c", 9000)))
    named = session.scalar(select(ItemRef).where(ItemRef.namespace == "lastfm:track"))
    assert len(exported) == 2
    assert named.item_id not in exported


def test_the_exports_title_and_detail_replace_a_pollers(session):
    ingest(
        session, adapter_of(poller("a", 2, title="Stand-in", item_hint=hint("Stand-in", album="?")))
    )
    ingest(session, adapter_of(export("a", 0)))
    (item,) = all_of(session, Item)
    assert (item.title, item.detail) == ("Song", {"album": "LP"})


def test_a_record_naming_no_item_is_stored_on_an_event_with_no_item(session):
    ingest(session, adapter_of(export("a", 0, item_ref=None, item_hint=None)))
    (event,) = all_of(session, Event)
    (observation,) = all_of(session, Observation)
    assert (event.item_id, observation.item_ref_id) == (None, None)


def test_a_ref_with_no_hint_finds_a_known_item_unchanged_and_creates_none(session):
    ingest(session, adapter_of(export("a", 0)))
    known, unknown = export("b", 1000, item_hint=None), export("c", 2000, uri="t2", item_hint=None)
    ingest(session, adapter_of(known, unknown))
    (item,) = all_of(session, Item)
    assert (item.title, item.detail) == ("Song", {"album": "LP"})
    events = sorted(all_of(session, Event), key=lambda e: e.started_at)
    assert [e.item_id for e in events] == [item.id, item.id, None]


def test_a_failure_in_the_second_batch_keeps_the_first_and_its_cursor(session):
    batches = (
        Batch((export("a", 0),), cursor={"n": 1}),
        Batch((export("b", 1000),), cursor={"n": object()}),
    )
    with pytest.raises(RuntimeError, match=r"\(text withheld\)"):
        ingest(session, FakeAdapter("spotify-export", *batches))
    assert [o.record_key for o in all_of(session, Observation)] == ["export:a"]
    assert session.scalar(select(Source.cursor)) == {"n": 1}
    (run,) = all_of(session, IngestRun)
    assert run.outcome is RunOutcome.FAILED
    assert run.counts["new"] == 1
    assert run.error.endswith("(text withheld)")


def test_a_failed_runs_error_is_cut_to_what_the_row_keeps(session):
    class Failing(FakeAdapter):
        def fetch(self, cursor=None):
            raise RuntimeError("x" * 301)

    with pytest.raises(RuntimeError):
        ingest(session, Failing("spotify-export"))
    (run,) = all_of(session, IngestRun)
    assert run.error == "x" * 300


def test_a_rejected_record_makes_the_run_partial_and_the_same_file_is_read_again(session):
    adapter = FakeAdapter("spotify-export", Batch((export("a", 0),), rejected=1))
    first = ingest(session, adapter, file_sha256="f" * 64)
    again = ingest(session, adapter, file_sha256="f" * 64)
    assert first.outcome is RunOutcome.PARTIAL
    assert (adapter.fetched, again.already_imported, again.counts["duplicate"]) == (2, False, 1)


def test_an_ok_file_is_not_read_again(session):
    adapter = FakeAdapter("spotify-export", Batch((export("a", 0),)))
    first = ingest(session, adapter, file_sha256="f" * 64)
    again = ingest(session, adapter, file_sha256="f" * 64)
    assert adapter.fetched == 1
    assert (again.already_imported, again.run_id, again.counts) == (
        True,
        first.run_id,
        first.counts,
    )


def test_a_re_offer_is_a_finished_run_and_the_hash_still_finds_the_import(session):
    adapter = FakeAdapter("spotify-export", Batch((export("a", 0),)))
    first = ingest(session, adapter, file_sha256="f" * 64)
    record_reoffer(session, key="spotify-export", files=3)
    session.rollback()
    (run,) = [r for r in all_of(session, IngestRun) if r.id != first.run_id]
    assert (run.outcome, run.file_sha256) == (RunOutcome.OK, None)
    assert run.finished_at is not None
    assert run.counts == {"new": 0, "already_imported": 3}
    assert ingest(session, adapter, file_sha256="f" * 64).run_id == first.run_id


def test_an_unset_owner_refuses_before_writing_anything(session, monkeypatch):
    monkeypatch.setattr(settings, "owner_id", None)
    with pytest.raises(RuntimeError, match="CONSTELLATE_OWNER_ID"):
        ingest(session, adapter_of(export("a", 0)))
    session.rollback()
    assert all_of(session, Source) == []


def test_a_source_of_another_owner_is_refused_and_nothing_is_written(session):
    make_source(session, key="spotify-export", owner_id=uuid.uuid4())
    session.commit()
    with pytest.raises(RuntimeError, match="another owner"):
        ingest(session, adapter_of(export("a", 0)))
    session.rollback()
    assert (all_of(session, IngestRun), all_of(session, Observation)) == ([], [])


def test_catalogue_facts_land_in_the_cache_and_not_in_raw_or_the_item(session):
    facts = Catalogue(length_ms=201_000, isrc="GB123", artists=("A", "B"), payload={"p": 1})
    ingest(session, adapter_of(poller("a", 0, catalogue=facts)))
    (row,) = all_of(session, CatalogueCache)
    ref = session.get(ItemRef, row.item_ref_id)
    assert (row.status, row.length_ms) == (CacheStatus.FOUND, 201_000)
    assert row.payload == {"p": 1, "isrc": "GB123", "artists": ["A", "B"]}
    assert (ref.namespace, ref.value) == ("spotify:track", "t1")
    assert all_of(session, Observation)[0].raw == {"key": "a"}
    assert all_of(session, Item)[0].detail == {"album": "LP"}


def test_a_refused_play_leaves_no_cache_row_and_no_item_of_its_own(session):
    ingest(session, adapter_of(export("a", 0)))
    facts = Catalogue(isrc="GB123")
    other = poller("a", 2, uri="t2", catalogue=facts)
    summary = ingest(session, adapter_of(other))
    assert summary.counts["refused"] == 1
    assert (all_of(session, CatalogueCache), len(all_of(session, Item))) == ([], 1)


def test_the_counts_add_up_to_the_records_read(session):
    ingest(session, adapter_of(export("far", 5000)))
    ingest(session, adapter_of(poller("a", 0)))
    drafts = (
        scrobble("matches-the-poller", 1),
        scrobble("fresh", 9000, title="Other"),
        scrobble("fresh", 9000, title="Other"),
        scrobble("meets-the-export", 5001),
    )
    batch = Batch(drafts, dropped={"no-title": 2}, rejected=1)
    summary = ingest(session, FakeAdapter("lastfm-scrobbles", batch))
    counts = summary.counts
    kept = {k: counts[k] for k in ("new", "repeated", "matched", "refused", "rejected")}
    assert kept == dict.fromkeys(kept, 1)
    read = len(drafts) + batch.rejected + sum(batch.dropped.values())
    assert sum(kept.values()) + sum(counts["dropped"].values()) == read


def test_the_count_of_replaced_live_observations_is_resourced(session):
    ingest(session, adapter_of(poller("a", 2)))
    ingest(session, adapter_of(scrobble("a", 3)))
    summary = ingest(session, adapter_of(export("a", 0)))
    assert (summary.counts["matched"], summary.counts["resourced"]) == (1, 2)


def test_the_service_lock_is_taken_before_a_batch_is_stored(engine, session_factory, session):
    if engine.dialect.name != "postgresql":
        pytest.skip("advisory locks are Postgres only")
    with session_factory() as holder:
        lock_service(holder, "spotify")
        session.execute(text("SET lock_timeout = '300ms'"))
        session.commit()
        with pytest.raises(RuntimeError, match="OperationalError"):
            ingest(session, adapter_of(export("a", 0)))
        holder.rollback()
    session.rollback()
    (run,) = all_of(session, IngestRun)
    assert run.outcome is RunOutcome.FAILED
    assert session.scalar(select(func.count(Observation.id))) == 0
