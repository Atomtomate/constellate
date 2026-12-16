"""Import a Google Takeout watch history: ``python -m constellate.importers.youtube_takeout``.

Takes the Takeout zip, the folder it was unpacked to, or the history file itself, and stores the
history through ``services.ingest.ingest``. It reads an English account's history.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from constellate.db import SessionLocal
from constellate.importers.files import import_files
from constellate.logging_config import configure_logging
from constellate.services.ingest import RunSummary, ingest, record_reoffer, record_unreadable
from constellate.sources.youtube_takeout import YoutubeTakeoutFile

DEFAULT_MEMBER = "watch-history.json"


def _store(data: bytes, sha256: str) -> RunSummary:
    with SessionLocal() as session:
        return ingest(session, YoutubeTakeoutFile(data), file_sha256=sha256)


def _reoffered(files: int) -> None:
    with SessionLocal() as session:
        record_reoffer(session, key=YoutubeTakeoutFile.key, files=files)


def _unreadable(error: str) -> None:
    with SessionLocal() as session:
        record_unreadable(
            session, key=YoutubeTakeoutFile.key, service=YoutubeTakeoutFile.service, error=error
        )


def main(argv: Sequence[str] | None = None) -> int:
    """Import the history at the path; returns 1 if it failed or was not found."""
    configure_logging()
    parser = argparse.ArgumentParser(prog="python -m constellate.importers.youtube_takeout")
    parser.add_argument("path", type=Path, help="the Takeout's zip, its folder, or the .json file")
    parser.add_argument(
        "--member",
        default=DEFAULT_MEMBER,
        help="the history file's name in a zip or folder, which Takeout translates with the "
        f"account's language (default {DEFAULT_MEMBER}); request the Takeout as JSON, not HTML",
    )
    args = parser.parse_args(argv)
    return import_files(args.path, (args.member,), _store, _reoffered, _unreadable)


if __name__ == "__main__":
    sys.exit(main())
