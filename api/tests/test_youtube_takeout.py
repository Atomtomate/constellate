import json
import logging
import shutil
import zipfile
from dataclasses import replace
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import pytest
from sqlalchemy import func, select

from constellate.config import settings
from constellate.importers import files
from constellate.importers import youtube_takeout as command
from constellate.models import CreatorRef, Event, Item, ItemRef, Observation
from constellate.sources import youtube_takeout as adapter
from constellate.sources.youtube_takeout import ENGLISH, GERMAN
from factories import OWNER

parse_record = partial(adapter.parse_record, language=ENGLISH)

FIXTURES = Path(__file__).parent / "fixtures" / "youtube_takeout"
HISTORY = FIXTURES / "watch-history.json"
GOOD = {
    "header": "YouTube",
    "title": "Watched Good Video",
    "titleUrl": "https://www.youtube.com/watch?v=GoodVideo01",
    "time": "2026-07-25T10:00:00.000Z",
    "activityControls": ["YouTube watch history"],
}
GUT = {
    **GOOD,
    "title": "Gutes Video angesehen",
    "activityControls": ["Web- & App-Aktivitäten", "YouTube-Wiedergabeverlauf"],
}
OWN_URL = "https://www.youtube.com/watch?v=GoodVideo01"
ALPHA = ("Alpha Video", [("Invented Channel", "channel", "channel")])
# The fixture's five watches, newest first: start, kind, title, channel.
WATCHES = [
    ("2026-07-24T12:34:56Z", "video", *ALPHA),
    (
        "2026-07-24T09:00:00Z",
        "video",
        "Invented Song",
        [("Invented Singer - Topic", "channel", "channel")],
    ),
    ("2026-07-23T15:00:00Z", None, None, None),
    ("2026-07-22T08:00:00Z", "video", "Beta Video", []),
    ("2026-07-21T18:30:15Z", "video", *ALPHA),
]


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


def run(args, capsys) -> tuple[int, str, str]:
    status = command.main([str(a) for a in args])
    out = capsys.readouterr()
    return status, out.out, out.err


def test_the_history_is_stored_as_its_watches_without_the_ad_and_a_second_run_adds_nothing(
    client, session_factory, capsys
):
    status, out, _ = run([HISTORY], capsys)
    assert (status, out) == (0, "watch-history.json: ok; new 5, dropped ad 1\n")

    events = client.get("/events", params={"limit": 200, "service": "youtube"}).json()["items"]
    shown = [
        (
            e["started_at"],
            e["item"] and e["item"]["kind"],
            e["item"] and e["item"]["title"],
            e["item"] and [(c["name"], c["kind"], c["role"]) for c in e["item"]["creators"]],
        )
        for e in events
    ]
    assert shown == WATCHES
    assert {(e["duration_ms"], e["duration_basis"]) for e in events} == {(None, "start_only")}
    periods = client.get(
        "/totals/periods", params={"since": "2026-07-21", "until": "2026-07-24"}
    ).json()["items"]
    assert sum(p["event_count"] for p in periods) == len(WATCHES)
    sources = client.get("/sources").json()["items"]
    assert [(s["key"], s["service"]) for s in sources] == [("youtube-takeout", "youtube")]

    before = counts(session_factory)
    status, out, _ = run([HISTORY], capsys)
    assert (status, out) == (0, "watch-history.json: already imported\n")
    assert counts(session_factory) == before
    (source,) = client.get("/sources").json()["items"]
    assert source["last_run"]["counts"] == {"new": 0, "already_imported": 1}


def test_what_is_stored_is_the_video_and_channel_ids_and_the_record_as_sent(
    session_factory, capsys
):
    run([HISTORY], capsys)
    with session_factory() as s:
        item_refs = {(r.namespace, r.value) for r in s.scalars(select(ItemRef))}
        creator_refs = {(r.namespace, r.value) for r in s.scalars(select(CreatorRef))}
        observations = list(s.scalars(select(Observation)))
    assert item_refs == {
        ("youtube:video", "AlphaVid001"),
        ("youtube:video", "MusicVid001"),
        ("youtube:video", "BetaVideo002"),
    }
    assert creator_refs == {
        ("youtube:channel", "UCinventedchannel01"),
        ("youtube:channel", "UCinventedtopic0002"),
    }
    sent = [r for r in json.loads(HISTORY.read_text()) if "details" not in r]
    assert sorted(o.raw["time"] for o in observations) == sorted(r["time"] for r in sent)
    assert all(o.raw in sent for o in observations)
    assert {o.raw["header"] for o in observations} == {"YouTube", "YouTube Music"}
    assert {(o.ended_at, o.duration_ms) for o in observations} == {(None, None)}
    assert {o.record_key for o in observations} == {
        "google-watch:AlphaVid001@2026-07-24T12:34:56.000Z",
        "google-watch:MusicVid001@2026-07-24T09:00:00.000Z",
        "google-watch:-@2026-07-23T15:00:00.000Z",
        "google-watch:BetaVideo002@2026-07-22T08:00:00.000Z",
        "google-watch:AlphaVid001@2026-07-21T18:30:15.000Z",
    }


@pytest.mark.parametrize(
    "time",
    [
        "2026-07-24T12:34:56Z",
        "2026-07-24T12:34:56.000Z",
        "2026-07-24T12:34:56.000000Z",
        "2026-07-24T14:34:56.000+02:00",
    ],
)
def test_one_instant_is_one_key_however_the_record_writes_it(time):
    draft = parse_record({**GOOD, "time": time})
    assert draft.record_key == "google-watch:GoodVideo01@2026-07-24T12:34:56.000Z"
    assert draft.started_at == datetime(2026, 7, 24, 12, 34, 56, tzinfo=UTC)


def test_a_key_is_cut_to_the_millisecond_not_rounded():
    draft = parse_record({**GOOD, "time": "2026-07-24T12:34:56.123987Z"})
    assert draft.record_key.endswith("@2026-07-24T12:34:56.123Z")


def test_the_same_watches_re_cut_and_timed_otherwise_are_all_duplicates(
    session_factory, capsys, tmp_path
):
    run([HISTORY], capsys)
    before = counts(session_factory)
    watches = json.loads(HISTORY.read_text())
    for record in watches:
        record["time"] = record["time"].replace(".000Z", "Z")
    write(tmp_path / "watch-history.json", watches[3:] + watches[:3])
    status, out, _ = run([tmp_path], capsys)
    assert status == 0
    assert "ok; duplicate 5, dropped ad 1" in out and "new" not in out
    assert counts(session_factory) == before


@pytest.mark.parametrize(
    "bad",
    [
        {**GOOD, "time": "yesterday"},
        {**GOOD, "time": "2026-07-25T10:00:00"},
        {**GOOD, "time": None},
        {**GOOD, "title": 7},
        {**GOOD, "titleUrl": ["a"]},
        {**GOOD, "subtitles": "Invented Channel"},
        {**GOOD, "title": "Watched Nul\x00Video"},
        {**GOOD, "title": "Gutes Video angesehen"},
        {**GOOD, "titleUrl": "https://www.youtube.com/shorts/GoodVideo01"},
        {**GOOD, "titleUrl": "https://www.youtube.com/watch?list=PLinvented"},
        {**GOOD, "titleUrl": "https://www.youtube.com/watch?v=bad%20id"},
        {**GOOD, "titleUrl": "https://www.youtube.com/watch?v=" + "x" * 65},
        {**GOOD, "details": [{"name": "An Invented Label"}]},
        "not an object",
    ],
)
def test_a_record_that_cannot_be_a_draft_is_rejected_and_the_good_one_beside_it_stored(
    session_factory, capsys, tmp_path, bad
):
    status, out, _ = run([write(tmp_path / "watch-history.json", [bad, GOOD])], capsys)
    assert status == 0
    assert "partial; new 1, rejected 1" in out
    assert counts(session_factory) == (1, 1, 1)


@pytest.mark.parametrize(
    ("url", "video_id"),
    [
        ("https://www.youtube.com/watch?v=Abc_-123", "Abc_-123"),
        ("https://www.youtube.com/watch?feature=share&v=Abc_-123&t=5", "Abc_-123"),
        ("https://music.youtube.com/watch?v=Abc_-123", "Abc_-123"),
        (None, None),
    ],
)
def test_the_video_is_the_v_parameter_and_without_one_there_is_no_item(url, video_id):
    draft = parse_record({**GOOD, "titleUrl": url})
    assert draft.record_key.startswith(f"google-watch:{video_id or '-'}@")
    if video_id:
        assert (draft.item_ref.namespace, draft.item_ref.value) == ("youtube:video", video_id)
        assert draft.item_hint.title == "Good Video"
    else:
        assert draft.item_ref is None and draft.item_hint is None


@pytest.mark.parametrize(
    "subtitle",
    [
        {"name": "Invented Channel", "url": "https://www.youtube.com/@invented"},
        {"name": "Invented Channel", "url": "https://www.youtube.com/channel/"},
        {"name": "Invented Channel"},
        {"url": "https://www.youtube.com/channel/UCinventedchannel01"},
    ],
)
def test_a_channel_without_its_id_or_name_is_no_creator_but_the_watch_is_kept(subtitle):
    draft = parse_record({**GOOD, "subtitles": [subtitle]})
    assert draft.item_hint.creators == ()


@pytest.mark.parametrize(
    ("title", "shown"),
    [
        ("Watched Good Video", "Good Video"),
        ("Watched Watched Twice", "Watched Twice"),
    ],
)
def test_only_a_leading_watched_is_stripped_from_the_title(title, shown):
    assert parse_record({**GOOD, "title": title}).item_hint.title == shown


@pytest.mark.parametrize("title", ["Watched ", "  ", None])
def test_a_watch_whose_record_has_no_title_describes_no_item_but_keeps_its_id(title):
    draft = parse_record({**GOOD, "title": title})
    assert draft.item_hint is None and draft.item_ref.value == "GoodVideo01"
    assert draft.record_key.startswith("google-watch:GoodVideo01@")


def test_rows_of_unknown_forms_are_warned_of_by_cause_and_never_by_content(
    session_factory, capsys, tmp_path, caplog
):
    unknown = [
        {**GUT, "title": "Secret"},
        {**GUT, "title": "Watched Secret", "time": "2026-07-25T11:00:00.000Z"},
        {**GUT, "details": [{"name": "Secret"}]},
        {**GUT, "time": "Secret"},
        {**GUT, "title": "Secret angesehen", "titleUrl": None},
    ]
    history = write(tmp_path / "watch-history.json", unknown)
    with caplog.at_level(logging.WARNING):
        assert "partial; rejected 5" in run([history], capsys)[1]
    assert counts(session_factory) == (0, 0, 0)
    assert [r.getMessage() for r in caplog.records] == [
        "2 rejected, the first at index 0: a title without 'angesehen' in its place",
        "1 rejected, the first at index 2: details that are not the ad label",
        "1 rejected, the first at index 3: ValueError",
        "1 rejected, the first at index 4: no titleUrl",
    ]


INVENTED = {**GOOD, "activityControls": ["Invented"]}


@pytest.mark.parametrize("rows", [[INVENTED, INVENTED], [GOOD, GUT], []])
def test_a_file_not_in_one_known_language_is_refused_whole_and_read_again_once_it_is_known(
    session_factory, capsys, tmp_path, monkeypatch, rows
):
    history = write(tmp_path / "watch-history.json", rows)
    status, out, err = run([history], capsys)
    assert (status, out) == (1, "")
    assert "do not name the watch history in English or German alone" in err
    assert counts(session_factory) == (0, 0, 0)

    if INVENTED in rows:
        monkeypatch.setitem(adapter.LANGUAGES, "Invented", replace(ENGLISH, control="Invented"))
        assert "ok; new 1, duplicate 1" in run([history], capsys)[1]


def test_a_german_takeout_imports_as_an_english_one_does(client, capsys, tmp_path):
    titles = ["Gutes Video", "Watched wird es", "Used Autos", "Viewed von oben", "Oft angesehen"]
    rows = [{**GUT, "title": f"{title} angesehen"} for title in titles]
    rows[0]["title"] = "Gutes Video\u00a0angesehen"
    rows[1]["subtitles"] = [
        {"name": "Kanal", "url": "https://www.youtube.com/channel/UCinventedchannel01"}
    ]
    ad = {**GUT, "details": [{"name": "Von Google Anzeigen"}]}
    rows += [
        {**GUT, "title": f"{OWN_URL} angesehen"},
        ad,
        {**ad, "title": "Hat Anzeigen auf der YouTube-Startseite angesehen", "titleUrl": None},
        {**GUT, "title": "Ein erfundener Satz"},
    ]
    for hour, row in enumerate(rows):
        row["time"] = f"2026-07-25T{23 - hour}:00:00.000Z"
        if hour < len(titles):
            row["titleUrl"] = f"https://www.youtube.com/watch?v=GutesVideo{hour}"
    target = tmp_path / "takeout.zip"
    with zipfile.ZipFile(target, "w") as archive:
        folder = "Takeout/YouTube und YouTube Music/Verlauf"
        archive.writestr(f"{folder}/Wiedergabeverlauf.json", json.dumps(rows))
        archive.writestr(f"{folder}/Suchverlauf.json", "[1]")
    out = run([target], capsys)[1]
    assert out == "Wiedergabeverlauf.json: partial; new 6, rejected 1, dropped ad 2\n"
    events = client.get("/events", params={"limit": 200}).json()["items"]
    assert [e["item"] and e["item"]["title"] for e in events] == [*titles, None]
    assert [c["name"] for c in events[1]["item"]["creators"]] == ["Kanal"]


@pytest.mark.parametrize("language", [ENGLISH, GERMAN])
def test_a_video_titled_by_its_own_url_describes_no_item_but_keeps_its_id(language):
    title = {"Watched": f"Watched {OWN_URL}", "angesehen": f"{OWN_URL} angesehen"}[language.verb]
    draft = adapter.parse_record({**GOOD, "title": title, "titleUrl": OWN_URL}, language)
    assert draft.item_hint is None and draft.item_ref.value == "GoodVideo01"
    assert draft.record_key == "google-watch:GoodVideo01@2026-07-25T10:00:00.000Z"


def test_an_unnamed_video_has_an_item_once_the_log_knows_it_and_not_before(
    client, capsys, tmp_path
):
    unnamed = {**GOOD, "title": f"Watched {OWN_URL}"}
    for day, record in enumerate([unnamed, GOOD, unnamed], start=1):
        watch = {**record, "time": f"2026-07-0{day}T10:00:00.000Z"}
        run([write(tmp_path / "watch-history.json", [watch])], capsys)
    events = client.get("/events").json()["items"]
    assert [e["item"] and e["item"]["title"] for e in events] == ["Good Video", "Good Video", None]


@pytest.mark.parametrize("language", [ENGLISH, GERMAN])
@pytest.mark.parametrize(
    ("url", "reason"),
    [
        ("https://www.youtube.com/post/Ugkinvented", "post"),
        ("https://music.youtube.com/", "visit"),
        ("https://www.youtube.com", "visit"),
    ],
)
def test_a_url_that_is_no_video_tells_a_post_and_a_visit_in_any_language(language, url, reason):
    record = {**GOOD, "title": "Invented wording", "titleUrl": url}
    assert adapter.parse_record(record, language) == reason


def test_posts_and_app_use_are_no_watches_and_leave_the_history_recognisable(capsys, tmp_path):
    post = {
        **GOOD,
        "title": "Viewed a post",
        "titleUrl": "https://www.youtube.com/post/Ugkinvented",
    }
    others = [post, {**post, "titleUrl": None}, {**GOOD, "title": "Used Shorts creation tools"}]
    others.append({**GOOD, "title": "Visited YouTube Music", "titleUrl": None})
    history = write(tmp_path / "watch-history.json", [GOOD, *others])
    out = run([history], capsys)[1]
    assert out.endswith("ok; new 1, dropped post 2, dropped app use 1, dropped visit 1\n")
    assert run([history], capsys)[1].endswith("already imported\n")


def test_an_ad_is_counted_once_in_a_history_of_more_than_one_batch(capsys, tmp_path):
    hours = [f"2026-07-{day:02d}T{hour:02d}:00:00Z" for day in range(1, 23) for hour in range(24)]
    watches = [{"title": "Watched a video that has been removed", "time": at} for at in hours]
    ad = {**GOOD, "details": [{"name": "From Google Ads"}]}
    out = run([write(tmp_path / "watch-history.json", [ad, *watches])], capsys)[1]
    assert "ok; new 528, dropped ad 1" in out


def test_the_channel_is_the_first_subtitle_with_its_id():
    subtitles = [
        {"name": "First", "url": "https://www.youtube.com/channel/UCfirst"},
        {"name": "Second", "url": "https://www.youtube.com/channel/UCsecond"},
    ]
    (creator,) = parse_record({**GOOD, "subtitles": subtitles}).item_hint.creators
    assert (creator.name, creator.ref.value) == ("First", "UCfirst")


def test_a_history_under_another_name_needs_the_member_option(capsys, tmp_path):
    target = tmp_path / "takeout.zip"
    with zipfile.ZipFile(target, "w") as archive:
        archive.write(HISTORY, "Takeout/YouTube/invented/invented-name.json")
    status, out, err = run([target], capsys)
    assert (status, out) == (1, "")
    assert "No file matching watch-history.json, Wiedergabeverlauf.json found." in err
    status, out, _ = run([target, "--member", "invented-name.json"], capsys)
    assert (status, out) == (0, "invented-name.json: ok; new 5, dropped ad 1\n")


def test_a_history_over_the_size_cap_is_a_failed_run_and_imports_once_it_can_be_read(
    client, capsys, monkeypatch
):
    with monkeypatch.context() as capped:
        capped.setattr(files, "MAX_FILE_BYTES", 50)
        assert run([HISTORY], capsys)[0] == 1
    (source,) = client.get("/sources").json()["items"]
    assert (source["key"], source["service"]) == ("youtube-takeout", "youtube")
    assert source["last_run"]["outcome"] == "failed"
    assert source["last_run"]["error"] == "watch-history.json: over 50 bytes"
    assert "ok; new 5" in run([HISTORY], capsys)[1]


def test_a_folder_holding_the_history_imports(session_factory, capsys, tmp_path):
    shutil.copytree(FIXTURES, tmp_path / "Takeout" / "history")
    assert run([tmp_path], capsys)[0] == 0
    assert counts(session_factory)[0] == len(WATCHES)
