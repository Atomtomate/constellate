"""Import Spotify's extended streaming history: ``python -m constellate.importers.spotify_export``.

Takes the zip Spotify sent, the folder it was unpacked to, or one ``.json`` file, and stores each
file through ``services.ingest.ingest``.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from constellate.db import SessionLocal
from constellate.importers.files import import_files
from constellate.logging_config import configure_logging
from constellate.services.ingest import RunSummary, ingest, record_reoffer, record_unreadable
from constellate.sources.spotify_export import SpotifyExportFile

MEMBER_PATTERNS = ("Streaming_History_Audio_*.json", "Streaming_History_Video_*.json")


def _store(data: bytes, sha256: str) -> RunSummary:
    with SessionLocal() as session:
        return ingest(session, SpotifyExportFile(data), file_sha256=sha256)


def _reoffered(files: int) -> None:
    with SessionLocal() as session:
        record_reoffer(session, key=SpotifyExportFile.key, files=files)


def _unreadable(error: str) -> None:
    with SessionLocal() as session:
        record_unreadable(
            session, key=SpotifyExportFile.key, service=SpotifyExportFile.service, error=error
        )


def main(argv: Sequence[str] | None = None) -> int:
    """Import every file at the path; returns 1 if one failed or none was found."""
    configure_logging()
    parser = argparse.ArgumentParser(prog="python -m constellate.importers.spotify_export")
    parser.add_argument("path", type=Path, help="the export's zip, its folder, or one .json file")
    return import_files(
        parser.parse_args(argv).path, MEMBER_PATTERNS, _store, _reoffered, _unreadable
    )


if __name__ == "__main__":
    sys.exit(main())
