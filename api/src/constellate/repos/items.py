"""Items, creators and the refs that name them (``docs/02-domain-model.md`` §1, §3).

Nothing here compares names: the same-title test of the name fallback is
``domain.matching.name_key``'s, and a caller picks among the candidates this module returns.
"""

import uuid
from collections.abc import Collection, Sequence
from typing import Any

from sqlalchemy import delete, exists, select
from sqlalchemy.orm import Session

from constellate.domain.vocab import CreatorKind, CreatorRole, ItemKind
from constellate.models import (
    Creator,
    CreatorRef,
    Event,
    Item,
    ItemCreator,
    ItemRef,
    Observation,
    Source,
)


def find_ref(s: Session, namespace: str, value: str) -> ItemRef | None:
    """Return the item ref a source named, or None if no item has it yet."""
    return s.scalar(select(ItemRef).where(ItemRef.namespace == namespace, ItemRef.value == value))


def get_item(s: Session, item_id: uuid.UUID) -> Item | None:
    """Return an item by id, without its relationships."""
    return s.get(Item, item_id)


def create_item(
    s: Session, *, service: str, kind: ItemKind, title: str, detail: dict[str, Any]
) -> Item:
    """Create an item, its title from the owner's own record and never from a catalogue."""
    item = Item(service=service, kind=kind, title=title, detail=detail)
    s.add(item)
    s.flush()
    return item


def update_item(s: Session, item: Item, *, title: str, detail: dict[str, Any]) -> None:
    """Replace an item's title and detail: the export's name replaces a stand-in's."""
    item.title = title
    item.detail = detail
    s.flush()


def add_ref(s: Session, item_id: uuid.UUID, namespace: str, value: str) -> ItemRef:
    """Name an item by one more ref; the pair is unique, so a taken one raises on flush."""
    ref = ItemRef(item_id=item_id, namespace=namespace, value=value)
    s.add(ref)
    s.flush()
    return ref


def delete_refs_in(s: Session, namespace: str) -> None:
    """Delete every item ref of one namespace, and the cache rows on them; the items stay.

    The caller deletes the observations naming these refs first: the foreign key refuses otherwise.
    """
    s.execute(delete(ItemRef).where(ItemRef.namespace == namespace))


def find_creator_by_ref(s: Session, namespace: str, value: str) -> Creator | None:
    """Return the creator a source named, or None if no creator has that ref yet."""
    return s.scalar(
        select(Creator)
        .join(CreatorRef, CreatorRef.creator_id == Creator.id)
        .where(CreatorRef.namespace == namespace, CreatorRef.value == value)
    )


def create_creator(s: Session, *, service: str, kind: CreatorKind, name: str) -> Creator:
    """Create a creator; name it by a ref with ``add_creator_ref``."""
    creator = Creator(service=service, kind=kind, name=name)
    s.add(creator)
    s.flush()
    return creator


def add_creator_ref(s: Session, creator_id: uuid.UUID, namespace: str, value: str) -> CreatorRef:
    """Name a creator by one more ref; the pair is the key, so a taken one raises on flush."""
    ref = CreatorRef(creator_id=creator_id, namespace=namespace, value=value)
    s.add(ref)
    s.flush()
    return ref


def replace_credits(
    s: Session, item_id: uuid.UUID, credits: Sequence[tuple[uuid.UUID, CreatorRole, int]]
) -> None:
    """Make the item's credits in each role the credits given: creator and position.

    Roles the credits do not mention are left alone, a creator repeated in a role counts once
    at its first position, and creators this leaves with no credit anywhere are deleted.
    """
    wanted: dict[tuple[uuid.UUID, CreatorRole], int] = {}
    for creator_id, role, position in credits:
        wanted.setdefault((creator_id, role), position)
    roles = {role for _, role in wanted}
    current = s.scalars(
        select(ItemCreator)
        .where(ItemCreator.item_id == item_id, ItemCreator.role.in_(roles))
        .execution_options(populate_existing=True)
    )
    dropped = []
    for link in current:
        if (link.creator_id, link.role) in wanted:
            link.position = wanted.pop((link.creator_id, link.role))
        else:
            s.delete(link)
            dropped.append(link.creator_id)
    s.add_all(
        ItemCreator(item_id=item_id, creator_id=creator_id, role=role, position=position)
        for (creator_id, role), position in wanted.items()
    )
    s.flush()
    _delete_uncredited(s, dropped)


def repoint_ref(s: Session, ref: ItemRef, item_id: uuid.UUID) -> list[uuid.UUID]:
    """Point an item ref at another item; return the events with an observation naming it.

    The caller re-resolves those events, and prunes the item left behind with ``prune_item``.
    """
    ref.item_id = item_id
    s.flush()
    return list(
        s.scalars(select(Observation.event_id).where(Observation.item_ref_id == ref.id).distinct())
    )


def items_of_creator(
    s: Session,
    creator_id: uuid.UUID,
    *,
    service: str,
    kind: ItemKind,
    role: CreatorRole,
    source_keys: Collection[str],
) -> list[Item]:
    """Return the items of a service and kind this creator is credited on in this role.

    Only items some observation from a source with one of ``source_keys`` names: a name ref may
    find what that source's records made, never an item only another source has seen.

    The candidates for a name ref's lookup: the caller picks the one whose title matches by
    ``name_key``, so a name's equality is decided in one place and not in SQL. Oldest first.
    """
    return list(
        s.scalars(
            select(Item)
            .join(ItemCreator, ItemCreator.item_id == Item.id)
            .where(
                ItemCreator.creator_id == creator_id,
                ItemCreator.role == role,
                Item.service == service,
                Item.kind == kind,
                exists().where(
                    ItemRef.item_id == Item.id,
                    Observation.item_ref_id == ItemRef.id,
                    Observation.source_id == Source.id,
                    Source.key.in_(source_keys),
                ),
            )
            .order_by(Item.id)
        )
    )


def prune_item(s: Session, item_id: uuid.UUID) -> bool:
    """Delete an item nothing depends on, with what hangs off it; say whether it was deleted.

    An item is kept while an event has it or an observation names one of its refs. Its refs,
    credits and cache rows go with it, and so do creators left with no credit. Called after
    re-sourcing deletes the observations a stand-in item was made for.
    """
    named_by_observation = exists().where(
        Observation.item_ref_id == ItemRef.id, ItemRef.item_id == item_id
    )
    named_by_event = exists().where(Event.item_id == item_id)
    if s.scalar(select(named_by_event | named_by_observation)):
        return False
    credited = list(s.scalars(select(ItemCreator.creator_id).where(ItemCreator.item_id == item_id)))
    s.execute(delete(Item).where(Item.id == item_id))
    _delete_uncredited(s, credited)
    return True


def _delete_uncredited(s: Session, creator_ids: Collection[uuid.UUID]) -> None:
    """Delete those of the creators that no item credits any more."""
    still_credited = exists().where(ItemCreator.creator_id == Creator.id)
    s.execute(delete(Creator).where(Creator.id.in_(creator_ids), ~still_credited))
