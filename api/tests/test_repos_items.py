import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from constellate.domain.vocab import CreatorKind, CreatorRole, ItemKind
from constellate.models import Creator, CreatorRef, Item, ItemCreator, ItemRef, Source
from constellate.repos import items
from factories import (
    make_creator,
    make_creator_ref,
    make_event,
    make_item,
    make_link,
    make_observation,
    make_ref,
    make_source,
)


def test_find_ref_finds_by_the_pair_and_misses_otherwise(session):
    ref = make_ref(session, namespace="spotify:track", value="abc")
    assert items.find_ref(session, "spotify:track", "abc").id == ref.id
    assert items.find_ref(session, "youtube:video", "abc") is None


def test_create_item_then_add_ref_and_find_it_again(session):
    item = items.create_item(
        session, service="youtube", kind=ItemKind.VIDEO, title="Clip", detail={"a": "b"}
    )
    items.add_ref(session, item.id, "youtube:video", "xyz")
    found = items.find_ref(session, "youtube:video", "xyz")
    assert found.item_id == item.id
    assert items.get_item(session, item.id).detail == {"a": "b"}


def test_update_item_replaces_title_and_detail(session):
    item = make_item(session, title="stand-in", detail={})
    items.update_item(session, item, title="Real", detail={"album": "A"})
    session.expire_all()
    assert (item.title, item.detail) == ("Real", {"album": "A"})


def test_update_item_stores_an_edit_of_the_loaded_detail(session):
    item = make_item(session, detail={"album": {"name": "A"}})
    session.expire_all()
    detail = dict(item.detail)
    detail["album"]["name"] = "B"
    items.update_item(session, item, title="Song", detail=detail)
    session.expire_all()
    assert item.detail == {"album": {"name": "B"}}


def test_find_creator_by_ref(session):
    ref = make_creator_ref(session, namespace="youtube:channel", value="UC1")
    assert items.find_creator_by_ref(session, "youtube:channel", "UC1").id == ref.creator_id
    assert items.find_creator_by_ref(session, "youtube:channel", "UC2") is None


def test_create_creator_and_add_ref(session):
    creator = items.create_creator(session, service="spotify", kind=CreatorKind.ARTIST, name="Ann")
    items.add_creator_ref(session, creator.id, "spotify:artist-name", "ann")
    assert items.find_creator_by_ref(session, "spotify:artist-name", "ann").name == "Ann"


def _credit(session, creator, role=CreatorRole.ALBUM_ARTIST, source_key="export", **item_over):
    item = make_item(session, **item_over)
    make_link(session, item_id=item.id, creator_id=creator.id, role=role)
    if source_key:
        ref = make_ref(session, item_id=item.id)
        source = session.scalar(select(Source).where(Source.key == source_key)) or make_source(
            session, key=source_key
        )
        make_observation(session, item_ref_id=ref.id, source_id=source.id)
    return item


def _found(session, creator, **over):
    kwargs = dict(
        service="spotify",
        kind=ItemKind.TRACK,
        role=CreatorRole.ALBUM_ARTIST,
        source_keys=["export"],
    )
    return items.items_of_creator(session, creator.id, **{**kwargs, **over})


def test_items_of_creator_narrows_by_creator_role_service_and_kind(session):
    creator = make_creator(session)
    wanted = _credit(session, creator, title="Album Song")
    _credit(session, creator, role=CreatorRole.ARTIST)
    _credit(session, creator, service="youtube")
    _credit(session, creator, kind=ItemKind.EPISODE)
    _credit(session, make_creator(session))
    assert [i.id for i in _found(session, creator)] == [wanted.id]


def test_items_of_creator_does_no_name_comparison(session):
    creator = make_creator(session)
    for title in ("Same", "SAME", "other"):
        _credit(session, creator, title=title)
    assert [i.title for i in _found(session, creator)] == ["Same", "SAME", "other"]


def test_items_of_creator_leaves_out_an_item_only_another_source_names(session):
    creator = make_creator(session)
    named = _credit(session, creator)
    _credit(session, creator, source_key="poller")
    _credit(session, creator, source_key=None)
    assert [i.id for i in _found(session, creator)] == [named.id]
    assert len(_found(session, creator, source_keys=["export", "poller"])) == 2


def _credits_of(session, item, role=None):
    rows = session.scalars(
        select(ItemCreator)
        .where(ItemCreator.item_id == item.id)
        .execution_options(populate_existing=True)
    )
    return {(c.creator_id, c.role, c.position) for c in rows if role in (None, c.role)}


def test_replace_credits_gives_a_new_item_its_credits_once_each_first_position_winning(session):
    item, ann, bo = make_item(session), make_creator(session), make_creator(session)
    items.replace_credits(
        session,
        item.id,
        [
            (ann.id, CreatorRole.ARTIST, 0),
            (bo.id, CreatorRole.ARTIST, 1),
            (ann.id, CreatorRole.ARTIST, 5),
        ],
    )
    assert _credits_of(session, item) == {
        (ann.id, CreatorRole.ARTIST, 0),
        (bo.id, CreatorRole.ARTIST, 1),
    }


def test_replace_credits_replaces_a_mentioned_role_only_and_prunes_orphaned_creators(session):
    item, kept, gone, album = (
        make_item(session),
        make_creator(session),
        make_creator(session),
        make_creator(session),
    )
    other = make_creator(session)
    make_link(session, item_id=item.id, creator_id=kept.id, role=CreatorRole.ARTIST, position=0)
    make_link(session, item_id=item.id, creator_id=gone.id, role=CreatorRole.ARTIST, position=1)
    make_link(session, item_id=item.id, creator_id=album.id, role=CreatorRole.ALBUM_ARTIST)
    make_link(session, creator_id=other.id)
    gone_id = gone.id
    items.replace_credits(session, item.id, [(kept.id, CreatorRole.ARTIST, 3)])
    assert _credits_of(session, item, CreatorRole.ARTIST) == {(kept.id, CreatorRole.ARTIST, 3)}
    assert len(_credits_of(session, item, CreatorRole.ALBUM_ARTIST)) == 1
    session.expire_all()
    assert session.get(Creator, gone_id) is None
    assert session.get(Creator, other.id) is not None


def test_repoint_ref_moves_the_ref_and_returns_each_event_naming_it_once(session):
    ref, target = make_ref(session), make_item(session)
    event = make_event(session)
    other = make_event(session)
    make_observation(session, item_ref_id=ref.id, event_id=event.id)
    make_observation(session, item_ref_id=ref.id, event_id=event.id)
    make_observation(session, item_ref_id=ref.id, event_id=other.id)
    make_observation(session, item_ref_id=make_ref(session).id)
    assert sorted(items.repoint_ref(session, ref, target.id)) == sorted([event.id, other.id])
    assert items.find_ref(session, ref.namespace, ref.value).item_id == target.id


def test_prune_item_removes_a_stand_in_with_its_refs_credits_and_creators(session):
    link = make_link(session)
    make_ref(session, item_id=link.item_id)
    creator_ref = make_creator_ref(session, creator_id=link.creator_id)
    item_id, creator_id, key = link.item_id, link.creator_id, creator_ref.value

    assert items.prune_item(session, item_id) is True
    session.expire_all()
    assert session.get(Item, item_id) is None
    assert session.get(Creator, creator_id) is None
    assert session.get(CreatorRef, ("spotify:artist-name", key)) is None
    assert session.scalar(select(func.count()).select_from(ItemRef)) == 0


def test_prune_item_keeps_a_creator_still_credited_elsewhere(session):
    creator = make_creator(session)
    gone = _credit(session, creator, source_key=None)
    _credit(session, creator)
    creator_id = creator.id
    assert items.prune_item(session, gone.id) is True
    session.expire_all()
    assert session.get(Creator, creator_id) is not None


def test_prune_item_refuses_while_an_event_has_the_item(session):
    item = make_item(session)
    make_event(session, item_id=item.id)
    assert items.prune_item(session, item.id) is False
    assert session.get(Item, item.id) is not None


def test_prune_item_refuses_while_an_observation_names_one_of_its_refs(session):
    ref = make_ref(session)
    make_observation(session, item_ref_id=ref.id)
    assert items.prune_item(session, ref.item_id) is False
    assert session.get(Item, ref.item_id) is not None


def test_delete_refs_in_removes_only_that_namespace(session):
    make_ref(session, namespace="lastfm:track")
    kept = make_ref(session, namespace="spotify:track")
    items.delete_refs_in(session, "lastfm:track")
    assert session.scalars(select(ItemRef.id)).all() == [kept.id]


def test_delete_refs_in_is_refused_while_an_observation_names_a_ref(session):
    ref = make_ref(session, namespace="lastfm:track")
    make_observation(session, item_ref_id=ref.id)
    with pytest.raises(IntegrityError):
        items.delete_refs_in(session, "lastfm:track")
