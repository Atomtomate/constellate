"""The log as plain dicts, one per event, for the export command to write as lines.

This docstring is the format's one description. A file is line-delimited UTF-8 JSON, one line per
event, oldest first, text unescaped. Every line has the same keys, null where there is nothing:
``id``, ``service``, ``started_at``, ``duration_ms``, ``duration_basis``, ``item`` (null, or
``id``, ``kind``, ``title``, ``detail`` and ``creators`` of ``id``, ``kind``, ``name``, ``role``)
and ``observations`` (``source``, ``record_key``, ``item_ref`` null or ``namespace`` and
``value``, ``started_at``, ``ended_at``, ``duration_ms``, ``duration_basis``, ``raw``). An instant
is ISO 8601 in UTC ending in ``Z``, with its fraction of a second where it has one. Ids are there
so that two refs merged into one item stay visibly one. ``raw`` is the source's own record,
which is what a later importer reads back.

Left out on purpose: every live observation, and each event only live sources saw, until a
Spotify export covers it (``docs/02-domain-model.md`` §4); creator refs, and an item's refs that
none of its observations here names; the catalogue cache; ingest runs
and cursors, which are this database's bookkeeping; sign-in sessions; and the owner id, there
being one owner.
"""

import datetime as dt
from collections.abc import Iterator
from typing import Any

from sqlalchemy.orm import Session

from constellate.domain.streams import LIVE_STREAMS, Stream, sources_of
from constellate.models import Event, Observation
from constellate.repos.events import events_recorded_by


def _instant(value: dt.datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(dt.UTC).isoformat().replace("+00:00", "Z")


def _observation(observation: Observation) -> dict[str, Any]:
    ref = observation.item_ref
    return {
        "source": observation.source.key,
        "record_key": observation.record_key,
        "item_ref": ref and {"namespace": ref.namespace, "value": ref.value},
        "started_at": _instant(observation.started_at),
        "ended_at": _instant(observation.ended_at),
        "duration_ms": observation.duration_ms,
        "duration_basis": observation.duration_basis.value,
        "raw": observation.raw,
    }


def _event(event: Event) -> dict[str, Any]:
    item = event.item
    return {
        "id": str(event.id),
        "service": event.service,
        "started_at": _instant(event.started_at),
        "duration_ms": event.duration_ms,
        "duration_basis": event.duration_basis.value,
        "item": item
        and {
            "id": str(item.id),
            "kind": item.kind.value,
            "title": item.title,
            "detail": item.detail,
            "creators": [
                {
                    "id": str(link.creator.id),
                    "kind": link.creator.kind.value,
                    "name": link.creator.name,
                    "role": link.role.value,
                }
                for link in item.creator_links
            ],
        },
        "observations": [_observation(o) for o in event.observations],
    }


def exported_events(session: Session) -> Iterator[dict[str, Any]]:
    """Yield each event the owner's own records resolve to, oldest first, as a plain dict.

    The sources that count are every stream's but the live ones, so a new source needs no edit
    here. Lazy: the log is read in chunks and never held whole.
    """
    own = sources_of(set(Stream) - LIVE_STREAMS)
    return (_event(event) for event in events_recorded_by(session, own))
