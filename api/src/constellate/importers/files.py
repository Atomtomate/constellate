"""What every file importer shares: finding the files, reading them capped, one report per file.

A leaf an entry point imports, so it may not import ``services/``: the command passes in the
functions that store, and keeps its own session and logging setup.
"""

import fnmatch
import hashlib
import logging
import sys
import zipfile
from collections.abc import Callable, Iterator, Sequence
from functools import partial
from pathlib import Path
from typing import Protocol

logger = logging.getLogger(__name__)

# Spotify cuts its history into 12 MB files, but Takeout writes the whole history as one file, at
# several hundred bytes a watch. The cap is only there to refuse a zip member that is no history.
MAX_FILE_BYTES = 256 * 1024 * 1024


def _wanted(name: str, patterns: Sequence[str]) -> bool:
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    return any(fnmatch.fnmatchcase(base, pattern) for pattern in patterns)


def _read_capped(size: int, read: Callable[[], bytes]) -> bytes:
    if size > MAX_FILE_BYTES:
        raise RuntimeError(f"over {MAX_FILE_BYTES} bytes")
    return read()


def _read_file(path: Path) -> bytes:
    return _read_capped(path.stat().st_size, path.read_bytes)


def iter_export_files(
    path: Path, patterns: Sequence[str]
) -> Iterator[tuple[str, Callable[[], bytes]]]:
    """Yield ``(name, read)`` for each export file in a zip, a directory or a single file.

    Name order. In a zip or a directory only files whose base name matches a pattern count; a
    single file is taken as given, and so is a zip that does not open. ``read`` returns the bytes,
    in memory and never extracted, or raises for a file that is damaged or over the size cap: the
    caller calls it, so one bad file is that file's failure. Call it before asking for the next
    file.
    """
    if path.is_dir():
        for found in sorted(
            p for p in path.rglob("*") if p.is_file() and _wanted(p.name, patterns)
        ):
            yield found.name, partial(_read_file, found)
    elif zipfile.is_zipfile(path):
        try:
            archive = zipfile.ZipFile(path)
        except Exception:  # a damaged table of contents raises more than BadZipFile
            yield path.name, partial(zipfile.ZipFile, path)  # the read fails the same way
            return
        with archive:
            for info in sorted(archive.infolist(), key=lambda i: i.filename):
                if info.is_dir() or not _wanted(info.filename, patterns):
                    continue
                read = partial(_read_capped, info.file_size, partial(archive.read, info))
                yield info.filename.rsplit("/", 1)[-1], read
    else:
        yield path.name, partial(_read_file, path)


def _why(error: Exception) -> str:
    # A RuntimeError is about the configuration, the size cap or an encrypted zip, or it is a run's
    # failure as ``ingest`` words it, so its text is safe to show; any other error could quote the
    # record it failed on.
    return str(error) if type(error) is RuntimeError else f"{type(error).__name__} (text withheld)"


class Report(Protocol):
    """What storing one file says of itself; its ``str`` is printed after the file's name."""

    already_imported: bool


def import_files(
    path: Path,
    patterns: Sequence[str],
    store: Callable[[bytes, str], Report],
    reoffered: Callable[[int], None],
    unreadable: Callable[[str], None],
) -> int:
    """Store every file at the path, printing a line for each; 1 if one failed or none matched.

    ``store(data, sha256_hex)`` runs the ingest. ``reoffered(files)`` is called once, when every
    file was already imported; ``unreadable(error)`` for each file that could not be read, since no
    ingest ran to record that. What is printed or passed on is never a record's content or the
    text of an error that could hold some.
    """
    if not path.exists():
        print("No such path.", file=sys.stderr)
        return 1
    failed = found = known = 0
    for name, read in iter_export_files(path, patterns):
        found += 1
        try:
            try:
                data = read()
            except Exception as error:
                unreadable(f"{name}: {_why(error)}")
                raise
            try:
                report = store(data, hashlib.sha256(data).hexdigest())
            except Exception:
                # The run and the printed line may name only the error's type; this says where.
                logger.exception("import: %s: failed", name)
                raise
        except Exception as error:
            failed += 1
            print(f"{name}: failed ({_why(error)})", file=sys.stderr)
            continue
        known += report.already_imported
        print(f"{name}: {report}")
    if not found:
        print(f"No file matching {', '.join(patterns)} found.", file=sys.stderr)
        return 1
    if known == found:
        reoffered(known)
    return 1 if failed else 0
