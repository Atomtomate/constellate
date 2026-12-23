"""The one write path of the log: persist what an adapter yields (ADR-0003).

Every importer and the poller call ``ingest``; nothing else writes an event or an observation.
The order of one batch is the ADR's, and ``docs/02-domain-model.md`` is the detail: §1 what a
run is, §2 what a draft is, §3 how a name ref finds its item, §4 how a re-sourced play and a
catalogue fact are treated.
"""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from constellate.config import settings
from constellate.domain.draft import Batch, CreatorHint, DraftEvent, identifier_in
from constellate.domain.matching import (
    NAME_REF_NAMESPACE,
    MatchWindows,
    Slot,
    credited_creator,
    name_key,
    pair_in_order,
    play_from_draft,
    same_play,
)
from constellate.domain.play import Play
from constellate.domain.precedence import resolve
from constellate.domain.streams import LIVE_STREAMS, Stream, sources_of, stream_of
from constellate.domain.vocab import CreatorRole
from constellate.models import (
    CacheStatus,
    Creator,
    Event,
    IngestRun,
    Item,
    ItemRef,
    Observation,
    RunOutcome,
    Source,
)
from constellate.repos import catalogue, events, items, observations
from constellate.repos import sources as source_repo
from constellate.services.sources import SourceAdapter, shown_error

WINDOWS = MatchWindows()
# An error's text is kept to this much of the run row.
MAX_ERROR_CHARS = 300


@dataclass(frozen=True)
class RunSummary:
    """What a run did, as its row says it; ``already_imported`` for a file read before."""

    run_id: uuid.UUID
    outcome: RunOutcome
    counts: dict[str, Any]
    already_imported: bool

    def __str__(self) -> str:
        """The run in one line, for a command to print: the outcome, then what was counted."""
        if self.already_imported:
            return "already imported"
        shown = [f"{k} {v}" for k, v in self.counts.items() if k != "dropped" and v]
        shown += [f"dropped {reason} {n}" for reason, n in self.counts.get("dropped", {}).items()]
        return f"{self.outcome.value}; {', '.join(shown) or 'no records'}"


def ingest(
    session: Session, adapter: SourceAdapter, *, file_sha256: str | None = None
) -> RunSummary:
    """Run an adapter to the end, one transaction per batch, and say how the run went.

    Commits itself: the run row first, so a failed batch cannot take it with it, then each
    batch with its cursor. A failure is recorded on the run and raised, both in the
    words of ``shown_error``. A file whose hash an
    ``ok`` run already imported returns that run's summary before the adapter is asked for
    anything; a ``partial`` or ``failed`` one is read again.
    """
    source = _owned_source(session, adapter.key, adapter.service)
    if file_sha256 is not None:
        done = source_repo.find_ok_run_by_hash(session, source.id, file_sha256)
        if done is not None:
            return RunSummary(done.id, RunOutcome.OK, done.counts or {}, True)
    run = source_repo.start_run(
        session, source, owner_id=source.owner_id, started_at=_now(), file_sha256=file_sha256
    )
    session.commit()

    keys = "new duplicate repeated named_later matched refused rejected resourced unmatched_live"
    counts: dict[str, Any] = {**dict.fromkeys(keys.split(), 0), "dropped": {}}
    given: dict[str, datetime] = {}
    span: list[datetime] = []
    failure = None
    try:
        for batch in adapter.fetch(source.cursor):
            # Counted on a copy, so a batch that rolls back leaves no count behind.
            counted = deepcopy(counts)
            _store_batch(session, adapter, source, run, batch, counted, given)
            session.commit()
            counts = counted
            span.extend(d.started_at for d in batch.drafts)
        if stream_of(adapter.key) is Stream.SPOTIFY_EXPORT and span:
            counts["unmatched_live"] = observations.count_observations_in_span(
                session, source_keys=sources_of(LIVE_STREAMS), lo=min(span), hi=max(span)
            )
        outcome = RunOutcome.PARTIAL if counts["rejected"] else RunOutcome.OK
        source_repo.finish_run(session, run, finished_at=_now(), outcome=outcome, counts=counts)
        session.commit()
    except Exception as raised:
        session.rollback()
        failure = shown_error(raised)
    if failure:
        # Outside the except: if this write fails as well, the log names both failures, and not the
        # withheld text as the context of the second.
        try:
            source_repo.finish_run(
                session,
                run,
                finished_at=_now(),
                outcome=RunOutcome.FAILED,
                counts=counts,
                error=str(failure)[:MAX_ERROR_CHARS],
            )
            session.commit()
        finally:
            raise failure
    return RunSummary(run.id, outcome, counts, False)


def record_reoffer(session: Session, *, key: str, files: int) -> None:
    """Leave one ``ok`` run for an import whose every file was known, so the owner can see it.

    For the whole import, not per file: a source's status follows its last run, and a known file
    beside a new one must not hide what the new one did. It carries no hash: that belongs to
    the run that imported the file, which is the one a look-up must find. Commits.
    """
    source = source_repo.get_source(session, key)
    now = _now()
    run = source_repo.start_run(session, source, owner_id=source.owner_id, started_at=now)
    counts = {"new": 0, "already_imported": files}
    source_repo.finish_run(session, run, finished_at=now, outcome=RunOutcome.OK, counts=counts)
    session.commit()


def record_unreadable(session: Session, *, key: str, service: str, error: str) -> None:
    """Leave a ``failed`` run for a file whose bytes could not be had, so the owner can see it.

    It carries no hash, there being no bytes to take one of, so a good copy of the file is new.
    The caller answers for ``error`` holding none of the file's content. Commits.
    """
    source = _owned_source(session, key, service)
    now = _now()
    run = source_repo.start_run(session, source, owner_id=source.owner_id, started_at=now)
    source_repo.finish_run(
        session,
        run,
        finished_at=now,
        outcome=RunOutcome.FAILED,
        counts={},
        error=error[:MAX_ERROR_CHARS],
    )
    session.commit()


def _owned_source(session: Session, key: str, service: str) -> Source:
    """The source, created on first use; a RuntimeError if the log has no owner or another."""
    owner_id = settings.owner_id
    if owner_id is None:
        raise RuntimeError("CONSTELLATE_OWNER_ID is not set; the log has no owner to stamp")
    source = source_repo.get_or_create_source(session, owner_id=owner_id, key=key, service=service)
    if source.owner_id != owner_id:
        raise RuntimeError(f"source {key!r} belongs to another owner than CONSTELLATE_OWNER_ID")
    return source


def _now() -> datetime:
    return datetime.now(UTC)


def _store_batch(
    s: Session,
    adapter: SourceAdapter,
    source: Source,
    run: IngestRun,
    batch: Batch,
    counts: dict[str, Any],
    given: dict[str, datetime],
) -> None:
    """Store one batch in ADR-0003's order; the caller commits.

    Adds to ``counts``, and to ``given`` the keys the run has been given so far, each with the
    start it came with.
    """
    events.lock_service(s, adapter.service)
    counts["rejected"] += batch.rejected
    for reason, count in batch.dropped.items():
        counts["dropped"][reason] = counts["dropped"].get(reason, 0) + count

    drafts = _undelivered(s, adapter, batch.drafts, counts, given)
    refs = [_resolve_item(s, adapter.service, d) for d in drafts]
    plays = [
        play_from_draft(d, ref.item_id if ref else None)
        for d, ref in zip(drafts, refs, strict=True)
    ]
    candidates = _candidates(s, adapter, drafts)
    paired = pair_in_order(
        [Slot(tuple(map(_play_of, e.observations))) for e in candidates], plays, WINDOWS
    )

    touched: set[uuid.UUID] = set()
    orphans: set[uuid.UUID] = set()
    moves: list[tuple[DraftEvent, ItemRef, list[ItemRef]]] = []
    for draft, ref, play, index in zip(drafts, refs, plays, paired, strict=True):
        event = candidates[index] if index is not None else None
        stream = stream_of(draft.source)
        if event is not None and stream in LIVE_STREAMS and _holds_export(event):
            counts["refused"] += 1
            if ref is not None:
                orphans.add(ref.item_id)
            continue
        if event is None:
            event = events.create_event(
                s,
                owner_id=run.owner_id,
                service=adapter.service,
                item_id=ref.item_id if ref else None,
                started_at=draft.started_at,
                duration_ms=draft.duration_ms,
                duration_basis=draft.duration_basis,
            )
            counts["new"] += 1
        else:
            if stream is Stream.SPOTIFY_EXPORT:
                removed, name_refs = _resource(s, event, play, orphans)
                counts["resourced"] += removed
                if ref is not None:
                    moves.append((draft, ref, name_refs))
            touched.add(event.id)
            counts["matched"] += 1
        observations.add_observation(
            s,
            owner_id=run.owner_id,
            event_id=event.id,
            source_id=source.id,
            ingest_run_id=run.id,
            record_key=draft.record_key,
            item_ref_id=ref.id if ref else None,
            started_at=draft.started_at,
            ended_at=draft.ended_at,
            duration_ms=draft.duration_ms,
            duration_basis=draft.duration_basis,
            raw=dict(draft.raw),
        )
        if ref is not None:
            _store_catalogue(s, source, ref, draft)

    # After the loop: whether a name has one exported item is known once the batch is stored.
    for draft, ref, name_refs in moves:
        touched.update(_move_name_refs(s, adapter.service, draft, ref, name_refs))
    for event_id in touched:
        _resolve_event(s, event_id)
    for item_id in orphans:
        items.prune_item(s, item_id)
    if batch.cursor is not None:
        source_repo.set_cursor(s, source, dict(batch.cursor))


def _undelivered(
    s: Session,
    adapter: SourceAdapter,
    drafts: Sequence[DraftEvent],
    counts: dict[str, Any],
    given: dict[str, datetime],
) -> list[DraftEvent]:
    """Drop the records the log already has, counting each; return the rest.

    By key: ``repeated`` for one this run was given before, ``duplicate`` for one an earlier run
    stored. Then by moment, for a record whose key has changed (``docs/02`` §2): ``duplicate``
    too, or ``named_later`` for one that gained its identifier.
    """
    stored = observations.existing_record_keys(s, [d.record_key for d in drafts])
    fresh: list[DraftEvent] = []
    for draft in drafts:
        if draft.record_key in given:
            counts["repeated"] += 1
        elif draft.record_key in stored:
            counts["duplicate"] += 1
        else:
            fresh.append(draft)
        given.setdefault(draft.record_key, draft.started_at)

    unclaimed: dict[tuple[object, ...], list[str]] = defaultdict(list)
    for o in observations.observations_starting_at(
        s, source_keys=sources_of({stream_of(adapter.key)}), instants=[d.started_at for d in fresh]
    ):
        # In a looped song the key may have come with another play, its place having moved.
        if given.get(o.record_key) != o.started_at:
            unclaimed[o.started_at, o.duration_ms].append(o.record_key)
    left: list[DraftEvent] = []
    for draft in fresh:
        own = identifier_in(draft.record_key)
        here = unclaimed[draft.started_at, draft.duration_ms]
        alike = [k for k in here if identifier_in(k) == own]
        gained = [k for k in here if own and identifier_in(k) is None]
        lost = [k for k in here if own is None and identifier_in(k)]
        if not (found := alike or gained or lost):
            left.append(draft)
            continue
        here.remove(found[0])
        given[found[0]] = draft.started_at
        counts["named_later" if found is gained else "duplicate"] += 1
    return left


def _candidates(s: Session, adapter: SourceAdapter, drafts: list[DraftEvent]) -> list[Event]:
    """Read the events a draft could also be of: near one in time, by a stream it pairs with.

    No others: one batch can span years, as the export's video file does, and would load every
    play its own stream ever recorded, to pair with none of them.
    """
    instants = [t for d in drafts for t in (d.started_at, d.ended_at) if t is not None]
    if not instants:
        return []
    return events.events_in_span(
        s,
        service=adapter.service,
        source_keys=sources_of(WINDOWS.partners(stream_of(adapter.key))),
        lo=min(instants) - WINDOWS.widest,
        hi=max(instants) + WINDOWS.widest,
    )


def _play_of(observation: Observation) -> Play:
    """Read a stored observation as the domain's value, names included for matching."""
    ref = observation.item_ref
    item = ref.item if ref is not None else None
    creator = None
    if item is not None:
        creator = credited_creator((c.role, c.position, c.creator.name) for c in item.creator_links)
    return Play(
        observation.source.key,
        ref.item_id if ref is not None else None,
        observation.started_at,
        observation.duration_ms,
        observation.duration_basis,
        observation.ended_at,
        item.title if item is not None else None,
        creator,
    )


def _holds_export(event: Event) -> bool:
    return any(stream_of(o.source.key) is Stream.SPOTIFY_EXPORT for o in event.observations)


def _resource(
    s: Session, event: Event, play: Play, orphans: set[uuid.UUID]
) -> tuple[int, list[ItemRef]]:
    """Delete an event's live observations; return the count and the name refs to move.

    Those are the refs of scrobbles that carry the export's own name for the ``play``: one that
    joined the event through the poller's URI alone may name another item.
    """
    live = [o for o in event.observations if stream_of(o.source.key) in LIVE_STREAMS]
    named = [o for o in live if o.item_ref is not None]
    orphans.update(o.item_ref.item_id for o in named)
    name_refs = [
        o.item_ref
        for o in named
        if o.item_ref.namespace == NAME_REF_NAMESPACE and same_play(play, _play_of(o))
    ]
    removed = observations.delete_event_observations(
        s, event.id, source_ids={o.source_id for o in live}
    )
    return removed, name_refs


def _move_name_refs(
    s: Session, service: str, draft: DraftEvent, ref: ItemRef, name_refs: list[ItemRef]
) -> set[uuid.UUID]:
    """Point re-sourced scrobbles' name refs at the export's item; return events to re-resolve.

    Only when that item is the one name match (``docs/02`` §3), asked once the export's own
    observations are stored.
    """
    moving = [r for r in name_refs if r.item_id != ref.item_id]
    target = _item_by_name(s, service, draft) if moving else None
    if target is None or target.id != ref.item_id:
        return set()
    return {e for r in moving for e in items.repoint_ref(s, r, target.id)}


def _resolve_event(s: Session, event_id: uuid.UUID) -> None:
    """Set an event's columns from every observation it now holds, re-read from the store."""
    event = events.get_event(s, event_id)
    resolved = resolve(_play_of(o) for o in event.observations)
    events.set_event_columns(
        s,
        event,
        item_id=resolved.item_id,
        started_at=resolved.started_at,
        duration_ms=resolved.duration_ms,
        duration_basis=resolved.duration_basis,
    )


def _creator(s: Session, service: str, hint: CreatorHint) -> Creator:
    if hint.ref is not None:
        found = items.find_creator_by_ref(s, hint.ref.namespace, hint.ref.value)
        if found is not None:
            return found
    creator = items.create_creator(s, service=service, kind=hint.kind, name=hint.name)
    if hint.ref is not None:
        items.add_creator_ref(s, creator.id, hint.ref.namespace, hint.ref.value)
    return creator


def _resolve_item(s: Session, service: str, draft: DraftEvent) -> ItemRef | None:
    """Find the ref a draft names, or create it and its item from the hint; None for no item."""
    named, hint = draft.item_ref, draft.item_hint
    ref = items.find_ref(s, named.namespace, named.value) if named else None
    if hint is None:
        return ref
    if ref is not None:
        if stream_of(draft.source) is Stream.SPOTIFY_EXPORT:
            _adopt_export_name(s, service, ref.item_id, draft)
        return ref
    item = _item_by_name(s, service, draft) if named.namespace == NAME_REF_NAMESPACE else None
    if item is None:
        item = items.create_item(
            s, service=service, kind=hint.kind, title=hint.title, detail=dict(hint.detail)
        )
        items.replace_credits(s, item.id, _credits(s, service, hint.creators))
    return items.add_ref(s, item.id, named.namespace, named.value)


def _item_by_name(s: Session, service: str, draft: DraftEvent) -> Item | None:
    """Return the one item a name ref belongs to: same album artist, same title; else None.

    Only items an export names count, so the poller's plays never change which item a scrobble
    gets. More than one match is no match: a name never merges two items (``docs/02`` §3).
    """
    hint = draft.item_hint
    name = credited_creator((c.role, c.position, c.name) for c in hint.creators)
    lead = next((c for c in hint.creators if c.name == name), None)
    if lead is None or lead.ref is None:
        return None
    creator = items.find_creator_by_ref(s, lead.ref.namespace, lead.ref.value)
    if creator is None:
        return None
    same = [
        item
        for item in items.items_of_creator(
            s,
            creator.id,
            service=service,
            kind=hint.kind,
            role=CreatorRole.ALBUM_ARTIST,
            source_keys=sources_of({Stream.SPOTIFY_EXPORT}),
        )
        if name_key(item.title) == name_key(hint.title)
    ]
    return same[0] if len(same) == 1 else None


def _credits(
    s: Session, service: str, creators: tuple[CreatorHint, ...]
) -> list[tuple[uuid.UUID, CreatorRole, int]]:
    return [(_creator(s, service, c).id, c.role, c.position) for c in creators]


def _adopt_export_name(s: Session, service: str, item_id: uuid.UUID, draft: DraftEvent) -> None:
    """Let the export's title, detail and credits replace a stand-in's (``docs/02`` §1).

    The credits replace the item's in each role the export gives, except a role with a credit
    that has no ref: nothing says whether the item already has it, and a second creator for one
    credit is worse than a missing one.
    """
    hint = draft.item_hint
    item = items.get_item(s, item_id)
    if item.title != hint.title or item.detail != dict(hint.detail):
        items.update_item(s, item, title=hint.title, detail=dict(hint.detail))
    unnamed = {c.role for c in hint.creators if c.ref is None}
    given = tuple(c for c in hint.creators if c.role not in unnamed)
    items.replace_credits(s, item.id, _credits(s, service, given))


def _store_catalogue(s: Session, source: Source, ref: ItemRef, draft: DraftEvent) -> None:
    """Write a draft's catalogue facts to the cache, never to the log (``docs/02`` §4)."""
    facts = draft.catalogue
    if facts is None:
        return
    catalogue.upsert_cache(
        s,
        item_ref_id=ref.id,
        source_id=source.id,
        fetched_at=_now(),
        status=CacheStatus.FOUND,
        length_ms=facts.length_ms,
        payload={**facts.payload, "isrc": facts.isrc, "artists": list(facts.artists)},
    )
