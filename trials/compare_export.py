"""Compare an export's files with what the log holds of them. Prints counts only, never content.

Run from a checkout's api/ with its venv, CONSTELLATE_DATABASE_URL set as it was for the import:

  python compare_export.py <zip, folder or file> [more of them]

It reads the files and the database itself and shares no code with the importers, so a mistake of
theirs shows here. It only reads. Give every export that was imported, not just the newest, and
one that is several files as its zip or its folder.
Exit status 1 means that a line marked with ! needs a look.
"""

import hashlib
import json
import os
import sys
import zipfile
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import NamedTuple
from urllib.parse import parse_qs, urlparse

from sqlalchemy import create_engine, text

MEMBERS = ("streaming_history_", "watch-history.json", "wiedergabeverlauf.json")
AD_LABELS = ("From Google Ads", "Von Google Anzeigen")
wrong = 0


class Row(NamedTuple):
    """What is kept of one record: enough to compare by, so a whole history fits in memory."""

    digest: bytes  # of every field but the address, which the log does not keep
    at: datetime  # ``ts`` or ``time``
    ms: int | None  # ``ms_played``
    video: str | None
    offline: bool
    ad: bool


class Stored(NamedTuple):
    """One event the log holds, with the record it came from."""

    row: Row
    event: str
    start: datetime
    ms: int | None
    title: str | None


def line(label: str, value: object, bad: bool = False) -> None:
    global wrong
    wrong += bad
    print(f"  {'!' if bad else ' '} {label:<66}{value:>12}")


def instant(value: object) -> datetime:
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)


def video_of(url_text: str | None) -> str | None:
    url = urlparse(url_text or "")
    parts = [part for part in url.path.split("/") if part]
    if (url.hostname or "").endswith("youtu.be"):
        return parts[0] if parts else None
    if parts[:1] == ["shorts"] and len(parts) > 1:
        return parts[1]
    return (parse_qs(url.query).get("v") or [None])[0]


def row_of(record: dict) -> Row:
    kept = {k: v for k, v in record.items() if not k.startswith("ip_addr")}
    details = record.get("details") or []
    return Row(
        hashlib.blake2b(json.dumps(kept, sort_keys=True).encode(), digest_size=12).digest(),
        instant(record["ts"] if "ts" in record else record["time"]),
        record.get("ms_played"),
        video_of(record.get("titleUrl")),
        record.get("offline") is True,
        any(isinstance(d, dict) and d.get("name") in AD_LABELS for d in details),
    )


def files(path: Path) -> Iterator[bytes]:
    """The bytes of every history file at a path, wherever it lies in a zip or a folder."""

    def wanted(name: str) -> bool:
        base = name.replace("\\", "/").rsplit("/", 1)[-1].lower()
        return base.endswith(".json") and base.startswith(MEMBERS)

    if path.is_dir():
        for found in sorted(p for p in path.rglob("*") if p.is_file() and wanted(p.name)):
            yield found.read_bytes()
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for name in sorted(n for n in archive.namelist() if wanted(n)):
                yield archive.read(name)
    else:
        yield path.read_bytes()


def stored(connection, service: str) -> list[Stored]:
    """Every event of a service that an export or a Takeout gave."""
    found = connection.execution_options(stream_results=True).execute(
        text(
            "SELECT o.raw, o.event_id, e.started_at, e.duration_ms, i.title"
            " FROM observation o JOIN source s ON s.id = o.source_id"
            " JOIN event e ON e.id = o.event_id LEFT JOIN item i ON i.id = e.item_id"
            " WHERE e.service = :service AND s.key IN"
            " ('spotify-export', 'youtube-takeout', 'google-portability')"
        ),
        {"service": service},
    )
    return [
        Stored(
            row_of(json.loads(raw) if isinstance(raw, str) else raw),
            str(event),
            instant(start),
            ms,
            title,
        )
        for raw, event, start, ms, title in found
    ]


def fullest(exports: list[list[Row]], key) -> Counter:
    """How many different rows the fullest export has under each key.

    Every export holds the whole history, so this is how many plays or watches there were.
    """
    most: Counter = Counter()
    for rows in exports:
        most |= Counter(key(row) for row in {row.digest: row for row in rows}.values())
    return most


def overlaps(plays: list[tuple[datetime, int]]) -> int:
    """How many plays start over 5 s before an earlier one was over: nobody hears two at once."""
    count, over = 0, None
    for start, ms in sorted(plays):
        if over is not None and start < over - timedelta(seconds=5):
            count += 1
        end = start + timedelta(milliseconds=ms)
        over = end if over is None else max(over, end)
    return count


def spotify(exports: list[list[Row]], log: list[Stored]) -> None:
    print("\nSpotify")
    rows = [row for export in exports for row in export]
    distinct = {row.digest: row for row in rows}
    have = {play.row.digest for play in log}
    moments = Counter((play.row.at, play.row.ms) for play in log)
    absent = sum(digest not in have for digest in distinct)
    most = fullest(exports, lambda row: (row.at, row.ms))
    lost = sum((most - moments).values())
    twice = sum(n - most[moment] for moment, n in moments.items() if n > most[moment] > 0)

    line("rows in the files", len(rows))
    line("of these, rows that repeat another one in every field", len(rows) - len(distinct))
    line("plays the log holds", len(log), bad=len({play.event for play in log}) != len(log))
    line("plays the files have and the log has not", lost, bad=lost > 0)
    line("plays the log has more often than the files", twice, bad=twice > 0)
    line("rows the log holds as another export wrote them", absent - lost)
    line("plays in the log that no file given here holds", len(have - set(distinct)))
    in_files = sum(row.ms for row in distinct.values() if row.digest in have)
    in_log = sum(play.ms for play in log if play.row.digest in distinct)
    line("hours played, in the log", round(sum(play.ms for play in log) / 3_600_000, 1))
    line("ms by which log and files differ", in_log - in_files, bad=in_log != in_files)
    line("plays with no name", sum(play.title is None for play in log))

    by_ts, moved = [], Counter()
    for play in log:
        derived = play.row.at - timedelta(milliseconds=play.row.ms)
        by_ts.append((derived, play.ms))
        early = (derived - play.start).total_seconds()
        if early:
            within = "a minute" if early <= 60 else "an hour" if early <= 3600 else "a day"
            moved["over a day" if early > 86400 else f"up to {within}"] += 1
            moved["not marked offline"] += not play.row.offline
            moved["later than the file allows"] += early < 0
    for label in ("up to a minute", "up to an hour", "up to a day", "over a day"):
        line(f"offline plays dated earlier than ts says, by {label}", moved[label])
    for label in ("not marked offline", "later than the file allows"):
        line(f"plays dated otherwise, {label}", moved[label], bad=moved[label] > 0)
    before, after = overlaps(by_ts), overlaps([(play.start, play.ms) for play in log])
    line("plays that overlap an earlier one, if ts alone dated them", before)
    line("plays that overlap an earlier one, as the log dates them", after, bad=after > before)


def youtube(exports: list[list[Row]], log: list[Stored]) -> None:
    print("\nYouTube")
    rows = [row for export in exports for row in export]
    distinct = {row.digest: row for row in rows}
    rest = [row for row in distinct.values() if not row.ad]
    watches = {(row.video, row.at) for row in rest if row.video}
    unnamed = {row.at for row in rest if not row.video} - {at for _, at in watches}
    held = Counter(play.row.at for play in log)
    exact = {(play.row.video, play.row.at) for play in log}
    absent = watches - exact
    lost = {(video, at) for video, at in absent if not held[at]}
    most = fullest([[row for row in export if not row.ad] for export in exports], lambda r: r.at)
    twice = sum(n - most[at] for at, n in held.items() if n > most[at] > 0)
    late = sum(play.start != play.row.at for play in log)
    titles = [play.title for play in log if play.title is not None]
    verb = sum(title.endswith("angesehen") for title in titles)

    line("rows in the files", len(rows))
    line("of these, rows that repeat another one in every field", len(rows) - len(distinct))
    line("ads, which are no watches", len(distinct) - len(rest))
    line("watches that name a video", len(watches))
    line("rows that name none: removed videos, posts, visits", len(unnamed))
    line("watches the log holds", len(log), bad=len({play.event for play in log}) != len(log))
    line("watches with no copy in the log", len(lost), bad=bool(lost))
    line("watches the log holds as another Takeout wrote them", len(absent) - len(lost))
    line("rows that name none and are in the log as a watch", sum(at in held for at in unnamed))
    strangers = exact - watches - {(None, at) for at in unnamed}
    line("watches in the log that no file given here holds", len(strangers))
    line("watches the log has more often than the files", twice, bad=twice > 0)
    line("watches dated otherwise than the file says", late, bad=late > 0)
    line("watches shown without a video", len(log) - len(titles))
    line("watches shown under a web address", sum(t.startswith("http") for t in titles))
    line("titles that still end in 'angesehen'", verb, bad=verb > len(titles) / 1000)


def main(paths: list[str]) -> int:
    url = os.environ.get("CONSTELLATE_DATABASE_URL")
    if not url or not paths:
        print(__doc__)
        return 2
    plays: list[list[Row]] = []
    watches: list[list[Row]] = []
    for path in paths:
        heard: list[Row] = []
        seen: list[Row] = []
        for data in files(Path(path)):
            rows = [row_of(record) for record in json.loads(data) if isinstance(record, dict)]
            (heard if rows and rows[0].ms is not None else seen).extend(rows)
        plays += [heard] if heard else []
        watches += [seen] if seen else []
    with create_engine(url).connect() as connection:
        if plays:
            spotify(plays, stored(connection, "spotify"))
        if watches:
            youtube(watches, stored(connection, "youtube"))
    if not plays and not watches:
        print("No history file found.")
        return 2
    print(f"\n{wrong} line(s) need a look." if wrong else "\nNothing needs a look.")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
