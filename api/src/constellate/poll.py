"""Activity poller entry point.

Run as ``python -m constellate.poll [source ...]`` by the OS scheduler. Each source named, or every
one when none is, runs once through ``ingest`` in a session of its own, so one source's failure
never stops the next. It exits 1 if any source failed, and 2 for a name no source has. Sources can
be named because they are due at different times (``docs/08-open-questions.md``, Q-E): a sampler
every few minutes, a pull once a day.

A source is added by one line in ``SOURCES``. While a setting it needs is missing it is skipped
with a log line and leaves no row. No source is registered yet; the command logs once and exits 0
so the scheduling infrastructure can be wired up before sources exist.
"""

import argparse
import logging
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from constellate.config import settings
from constellate.db import SessionLocal
from constellate.domain.draft import Batch
from constellate.logging_config import configure_logging
from constellate.services.ingest import ingest
from constellate.services.sources import SourceAdapter

# Named, not __name__: run as `python -m constellate.poll` this module is `__main__`, which is
# no child of the "constellate" logger the handler is installed on, and the line would be lost.
logger = logging.getLogger("constellate.poll")

#: Each source's adapter class, in the order they run, with the names of the settings its
#: constructor takes, in that order. The key and the service are read from the class.
SOURCES: dict[type[SourceAdapter], tuple[str, ...]] = {}


def _shown(error: Exception) -> RuntimeError:
    """Return the error in words safe to store and log, as ``SourceAdapter.fetch`` sets out.

    A new exception, because the log also prints the text of whatever an old one was raised
    from. It keeps the traceback, so the log still says which line failed.
    """
    text = str(error) if type(error) is RuntimeError else f"{type(error).__name__} (text withheld)"
    return RuntimeError(text).with_traceback(error.__traceback__)


class _Guarded:
    """A source as ``ingest`` runs it, its failures worded by ``_shown``.

    The adapter is built inside ``fetch``, so one that cannot be built leaves a failed run too.
    """

    def __init__(self, source: type[SourceAdapter], needs: tuple[str, ...]) -> None:
        self.key = source.key
        self.service = source.service
        self._source = source
        self._needs = needs

    def fetch(self, cursor: Mapping[str, Any] | None = None) -> Iterator[Batch]:
        """Build the adapter from its settings and yield its batches."""
        try:
            adapter = self._source(*[getattr(settings, name) for name in self._needs])
            yield from adapter.fetch(cursor)
        except Exception as error:
            raise _shown(error) from None


def _poll(source: type[SourceAdapter], needs: tuple[str, ...]) -> bool:
    """Run one source and log how it went; False if it failed."""
    missing = [f"CONSTELLATE_{name.upper()}" for name in needs if not getattr(settings, name)]
    if missing:
        logger.info("poll: %s: skipped, not set: %s", source.key, ", ".join(missing))
        return True
    try:
        with SessionLocal() as session:
            summary = ingest(session, _Guarded(source, needs))
    except Exception:
        logger.exception("poll: %s: failed", source.key)
        return False
    logger.info("poll: %s: %s", source.key, summary)
    return True


def main(argv: Sequence[str] | None = None) -> int:
    """Run the sources named, or every one; returns 1 if any failed, else 0."""
    configure_logging()
    parser = argparse.ArgumentParser(prog="python -m constellate.poll")
    parser.add_argument(
        "sources",
        nargs="*",
        metavar="source",
        choices=[source.key for source in SOURCES],
        help="the key of a source to run; every source runs when none is named",
    )
    named = parser.parse_args(argv).sources
    if not SOURCES:
        logger.info("poll: no sources configured, nothing to do")
    results = [
        _poll(source, needs)
        for source, needs in SOURCES.items()
        if not named or source.key in named
    ]
    return 0 if all(results) else 1


if __name__ == "__main__":
    import sys

    sys.exit(main())
