"""Import Spotify's extended streaming history: ``python -m constellate.importers.spotify_export``.

Takes the zip Spotify sent, the folder it was unpacked to, or one ``.json`` file, and stores each
file through ``services.ingest.ingest``. A file already imported is recognised by its hash and
adds nothing. It prints counts, never a record's content or the text of an error that could
hold some.
"""

import argparse
import fnmatch
import hashlib
import sys
import zipfile
from collections.abc import Iterator, Sequence
from pathlib import Path

from constellate.db import SessionLocal
from constellate.logging_config import configure_logging
from constellate.services.ingest import ingest
from constellate.sources.spotify_export import SpotifyExportFile

MEMBER_PATTERNS = ("Streaming_History_Audio_*.json", "Streaming_History_Video_*.json")
# A file of 12 MB is what Spotify writes; a member far past that is not an export.
MAX_FILE_BYTES = 64 * 1024 * 1024


def _counts(counts: dict) -> str:
    shown = {k: v for k, v in counts.items() if k != "dropped" and v}
    return ", ".join(f"{k} {v}" for k, v in shown.items()) or "no records"


def _wanted(name: str) -> bool:
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    return any(fnmatch.fnmatchcase(base, pattern) for pattern in MEMBER_PATTERNS)


def _read_capped(path: Path) -> bytes | None:
    return None if path.stat().st_size > MAX_FILE_BYTES else path.read_bytes()


def iter_export_files(path: Path) -> Iterator[tuple[str, bytes | None]]:
    """Yield ``(name, bytes)`` of each export file in a zip, a directory or a single file.

    Name order. In a zip or a directory only the audio and video history files count; a single
    file is taken as given. Everything is read in memory, never extracted. A file over the size
    cap is not read: its bytes are ``None``, so the caller can report it and go on.
    """
    if path.is_dir():
        for found in sorted(p for p in path.rglob("*") if p.is_file() and _wanted(p.name)):
            yield found.name, _read_capped(found)
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for info in sorted(archive.infolist(), key=lambda i: i.filename):
                if info.is_dir() or not _wanted(info.filename):
                    continue
                big = info.file_size > MAX_FILE_BYTES
                yield info.filename.rsplit("/", 1)[-1], None if big else archive.read(info)
    else:
        yield path.name, _read_capped(path)


def main(argv: Sequence[str] | None = None) -> int:
    """Import every file at the path; returns 1 if one failed or none was found."""
    configure_logging()
    parser = argparse.ArgumentParser(prog="python -m constellate.importers.spotify_export")
    parser.add_argument("path", type=Path, help="the export's zip, its folder, or one .json file")
    path = parser.parse_args(argv).path
    if not path.exists():
        print("No such path.", file=sys.stderr)
        return 1
    failed = found = 0
    try:
        for name, data in iter_export_files(path):
            found += 1
            if data is None:
                failed += 1
                print(f"{name}: failed (over {MAX_FILE_BYTES} bytes)", file=sys.stderr)
                continue
            try:
                with SessionLocal() as session:
                    summary = ingest(
                        session,
                        SpotifyExportFile(name, data),
                        file_sha256=hashlib.sha256(data).hexdigest(),
                    )
            except Exception as error:
                failed += 1
                # The service raises a RuntimeError only about the configuration, so its text is
                # safe to show; any other error could quote the record it failed on.
                why = str(error) if type(error) is RuntimeError else type(error).__name__
                print(f"{name}: failed ({why})", file=sys.stderr)
                continue
            if summary.already_imported:
                print(f"{name}: already imported")
            else:
                print(f"{name}: {summary.outcome.value}; {_counts(summary.counts)}")
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        failed += 1
        print(f"{path.name}: unreadable ({type(error).__name__})", file=sys.stderr)
    if not found and not failed:
        print("No Streaming_History_Audio or Video file found.", file=sys.stderr)
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
