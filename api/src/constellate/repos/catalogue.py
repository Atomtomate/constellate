"""The catalogue cache, read under its freshness rule (``docs/02-domain-model.md`` §4)."""

import datetime as dt
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import Subquery, delete, func, or_, select
from sqlalchemy.orm import Session

from constellate.models import CacheStatus, CatalogueCache, ItemRef

#: A row older than this is read as absent. YouTube's rule is thirty days, and the cache is
#: one table, so one number holds it for every source (a shorter source rule is a later job).
CACHE_MAX_AGE = timedelta(days=30)
#: A row older than this is fetched again, which leaves five daily runs to succeed before it goes.
CACHE_REFRESH_AGE = timedelta(days=25)


def _oldest_fresh(now: dt.datetime) -> dt.datetime:
    """The oldest ``fetched_at`` still read: one rule for a row read, summed or deleted."""
    return now - CACHE_MAX_AGE


def upsert_cache(
    s: Session,
    *,
    item_ref_id: uuid.UUID,
    source_id: uuid.UUID,
    fetched_at: dt.datetime,
    status: CacheStatus,
    length_ms: int | None,
    payload: dict[str, Any] | None,
) -> CatalogueCache:
    """Write what a catalogue said about an item ref, replacing any earlier answer."""
    row = s.get(CatalogueCache, item_ref_id)
    if row is None:
        row = CatalogueCache(item_ref_id=item_ref_id)
        s.add(row)
    row.source_id = source_id
    row.fetched_at = fetched_at
    row.status = status
    row.length_ms = length_ms
    row.payload = payload
    s.flush()
    return row


def get_cache(s: Session, item_ref_id: uuid.UUID, *, now: dt.datetime) -> CatalogueCache | None:
    """Return the cache row for an item ref, or None if there is none or it is over 30 days old.

    A stale row is not deleted here; it is simply never read, so a read stays a read.
    """
    row = s.get(CatalogueCache, item_ref_id)
    if row is None or row.fetched_at < _oldest_fresh(now):
        return None
    return row


def fresh_length_by_item(now: dt.datetime) -> Subquery:
    """Select ``(item_id, length_ms)``: each item's longest fresh found length across its refs.

    An item with no such row has no length, so a join on it must be an outer one. Freshness is
    ``get_cache``'s, to the second.
    """
    return (
        select(ItemRef.item_id, func.max(CatalogueCache.length_ms).label("length_ms"))
        .join(CatalogueCache, CatalogueCache.item_ref_id == ItemRef.id)
        .where(
            CatalogueCache.status == CacheStatus.FOUND,
            CatalogueCache.length_ms.is_not(None),
            CatalogueCache.fetched_at >= _oldest_fresh(now),
        )
        .group_by(ItemRef.item_id)
        .subquery()
    )


def refs_due(s: Session, *, namespace: str, now: dt.datetime) -> dict[str, uuid.UUID]:
    """Map each ref value of a namespace to its id where it has no cache row or an old one.

    A row that says "not found" ages like any other, so what a catalogue did not know is asked
    again (``docs/02-domain-model.md`` §4).
    """
    rows = s.execute(
        select(ItemRef.value, ItemRef.id)
        .outerjoin(CatalogueCache, CatalogueCache.item_ref_id == ItemRef.id)
        .where(
            ItemRef.namespace == namespace,
            or_(
                CatalogueCache.item_ref_id.is_(None),
                CatalogueCache.fetched_at < now - CACHE_REFRESH_AGE,
            ),
        )
        .order_by(ItemRef.id)
    )
    return {value: ref_id for value, ref_id in rows}


def delete_expired_cache(s: Session, *, now: dt.datetime) -> int:
    """Delete every row a read already treats as absent, and return how many."""
    expired = delete(CatalogueCache).where(CatalogueCache.fetched_at < _oldest_fresh(now))
    return s.execute(expired).rowcount
