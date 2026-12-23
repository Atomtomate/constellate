"""Activity poller entry point.

Run as ``python -m constellate.poll`` by the OS scheduler. It runs every source in ``SOURCES``
once, in that order, each through ``ingest`` in a session of its own, so one source's failure
never stops the next. It exits 1 if any source failed.

A source is added by one line in ``SOURCES``: its key and a builder that returns its adapter,
or None while a setting it needs is missing, which skips the source with a log line and leaves
no row. No source is registered yet; the command logs once and exits 0 so the scheduling
infrastructure can be wired up before sources exist.
"""

import logging
from collections.abc import Callable, Iterator, Mapping
from typing import Any

from constellate.db import SessionLocal
from constellate.domain.draft import Batch
from constellate.logging_config import configure_logging
from constellate.services.ingest import ingest
from constellate.services.sources import SourceAdapter

# Named, not __name__: run as `python -m constellate.poll` this module is `__main__`, which is
# no child of the "constellate" logger the handler is installed on, and the line would be lost.
logger = logging.getLogger("constellate.poll")

SOURCES: dict[str, Callable[[], SourceAdapter | None]] = {}


def _shown(error: Exception) -> RuntimeError:
    """Return the error in words safe to store and log, as ``SourceAdapter.fetch`` sets out.

    A new exception, because the log also prints the text of whatever an old one was raised
    from. It keeps the traceback, so the log still says which line failed.
    """
    text = str(error) if type(error) is RuntimeError else f"{type(error).__name__} (text withheld)"
    return RuntimeError(text).with_traceback(error.__traceback__)


class _Guarded:
    """An adapter whose failures reach ``ingest`` through ``_shown``."""

    def __init__(self, adapter: SourceAdapter) -> None:
        self._adapter = adapter
        self.key = adapter.key
        self.service = adapter.service

    def fetch(self, cursor: Mapping[str, Any] | None = None) -> Iterator[Batch]:
        """Yield the adapter's batches; any error it raises comes out as ``_shown`` makes it."""
        try:
            yield from self._adapter.fetch(cursor)
        except Exception as error:
            raise _shown(error) from None


def _poll(key: str, build: Callable[[], SourceAdapter | None]) -> bool:
    """Run one source and log how it went; False if it failed."""
    try:
        adapter = build()
    except Exception as error:
        logger.error("poll: %s: could not be built", key, exc_info=_shown(error))
        return False
    if adapter is None:
        logger.info("poll: %s: not configured, skipped", key)
        return True
    try:
        with SessionLocal() as session:
            summary = ingest(session, _Guarded(adapter))
    except Exception:
        logger.exception("poll: %s: failed", key)
        return False
    logger.info("poll: %s: %s", key, summary)
    return True


def main() -> int:
    """Poll every registered source; returns 1 if any failed, else 0."""
    configure_logging()
    if not SOURCES:
        logger.info("poll: no sources configured, nothing to do")
        return 0
    results = [_poll(key, build) for key, build in SOURCES.items()]
    return 0 if all(results) else 1


if __name__ == "__main__":
    import sys

    sys.exit(main())
