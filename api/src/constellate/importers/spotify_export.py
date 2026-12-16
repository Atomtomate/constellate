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
from collections.abc import Callable, Iterator, Sequence
from functools import partial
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


def _read_capped(size: int, read: Callable[[], bytes]) -> bytes:
    if size > MAX_FILE_BYTES:
        raise RuntimeError(f"over {MAX_FILE_BYTES} bytes")
    return read()


def _read_file(path: Path) -> bytes:
    return _read_capped(path.stat().st_size, path.read_bytes)


def iter_export_files(path: Path) -> Iterator[tuple[str, Callable[[], bytes]]]:
    """Yield ``(name, read)`` for each export file in a zip, a directory or a single file.

    Name order. In a zip or a directory only the audio and video history files count; a single
    file is taken as given. ``read`` returns the bytes, in memory and never extracted, or raises
    for a file that is damaged or over the size cap: the caller calls it, so one bad file is
    that file's failure. Call it before asking for the next file.
    """
    if path.is_dir():
        for found in sorted(p for p in path.rglob("*") if p.is_file() and _wanted(p.name)):
            yield found.name, partial(_read_file, found)
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for info in sorted(archive.infolist(), key=lambda i: i.filename):
                if info.is_dir() or not _wanted(info.filename):
                    continue
                read = partial(_read_capped, info.file_size, partial(archive.read, info))
                yield info.filename.rsplit("/", 1)[-1], read
    else:
        yield path.name, partial(_read_file, path)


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
        for name, read in iter_export_files(path):
            found += 1
            try:
                data = read()
                with SessionLocal() as session:
                    summary = ingest(
                        session,
                        SpotifyExportFile(data),
                        file_sha256=hashlib.sha256(data).hexdigest(),
                    )
            except Exception as error:
                failed += 1
                # A RuntimeError is about the configuration, the size cap or an encrypted zip, so
                # its text is safe to show; any other error could quote the record it failed on.
                why = str(error) if type(error) is RuntimeError else type(error).__name__
                print(f"{name}: failed ({why})", file=sys.stderr)
                continue
            if summary.already_imported:
                print(f"{name}: already imported")
            else:
                print(f"{name}: {summary.outcome.value}; {_counts(summary.counts)}")
    except (OSError, zipfile.BadZipFile) as error:
        failed += 1
        print(f"{path.name}: unreadable ({type(error).__name__})", file=sys.stderr)
    if not found and not failed:
        print("No Streaming_History_Audio or Video file found.", file=sys.stderr)
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
