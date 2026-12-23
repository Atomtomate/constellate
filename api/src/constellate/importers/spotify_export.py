"""Import Spotify's extended streaming history: ``python -m constellate.importers.spotify_export``.

Takes the zip Spotify sent, the folder it was unpacked to, or one ``.json`` file, and stores each
file through ``services.ingest.ingest``. Once every record of every file is in, the live plays the
audio files cover and do not hold are deleted (``docs/02-domain-model.md`` §4).
"""

import argparse
import sys
from collections.abc import Sequence
from datetime import datetime
from fnmatch import fnmatchcase
from functools import partial
from pathlib import Path

from constellate.db import SessionLocal
from constellate.importers.files import import_files, iter_export_files
from constellate.logging_config import configure_logging
from constellate.models import RunOutcome
from constellate.services.ingest import RunSummary, ingest, record_reoffer, record_unreadable
from constellate.services.retention import delete_unexported
from constellate.sources.spotify_export import SpotifyExportFile

AUDIO_FILES = "Streaming_History_Audio_*.json"
MEMBER_PATTERNS = (AUDIO_FILES, "Streaming_History_Video_*.json")


def _store(outcomes: set[RunOutcome], data: bytes, sha256: str) -> RunSummary:
    with SessionLocal() as session:
        summary = ingest(session, SpotifyExportFile(data), file_sha256=sha256)
    outcomes.add(summary.outcome)
    return summary


def _reoffered(files: int) -> None:
    with SessionLocal() as session:
        record_reoffer(session, key=SpotifyExportFile.key, files=files)


def _unreadable(error: str) -> None:
    with SessionLocal() as session:
        record_unreadable(
            session, key=SpotifyExportFile.key, service=SpotifyExportFile.service, error=error
        )


def _audio_starts(path: Path) -> list[datetime]:
    """When each play of the audio files started.

    Read from the files again, because one imported before was not parsed. The video file is left
    out: it can span years, and says nothing of the songs heard in them.
    """
    return [
        draft.started_at
        for name, read in iter_export_files(path, MEMBER_PATTERNS)
        if fnmatchcase(name, AUDIO_FILES)
        for batch in SpotifyExportFile(read()).fetch()
        for draft in batch.drafts
    ]


def main(argv: Sequence[str] | None = None) -> int:
    """Import every file at the path; returns 1 if one failed or none was found."""
    configure_logging()
    parser = argparse.ArgumentParser(prog="python -m constellate.importers.spotify_export")
    parser.add_argument("path", type=Path, help="the export's zip, its folder, or one .json file")
    path = parser.parse_args(argv).path
    outcomes: set[RunOutcome] = set()
    failed = import_files(path, MEMBER_PATTERNS, partial(_store, outcomes), _reoffered, _unreadable)
    if failed or outcomes != {RunOutcome.OK}:
        return failed
    if starts := _audio_starts(path):
        with SessionLocal() as session:
            gone = delete_unexported(
                session, service=SpotifyExportFile.service, first=min(starts), last=max(starts)
            )
        if gone:
            print(f"Deleted {gone} live play(s) that these files cover and do not hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
