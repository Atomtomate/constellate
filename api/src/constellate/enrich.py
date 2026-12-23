"""Catalogue enrichment entry point: how long each YouTube video the log names is.

Run as ``python -m constellate.enrich``, once a day: it deletes the cache rows over 30 days old,
then asks YouTube about the videos that have no row or one over 25 days old. Without
``CONSTELLATE_YOUTUBE_API_KEY`` it still deletes, logs that it asked nothing and exits 0. It exits
1 on a failure, which it logs and leaves on the run.
"""

import logging

from constellate.config import settings
from constellate.db import SessionLocal
from constellate.logging_config import configure_logging
from constellate.services.enrich import delete_expired, enrich
from constellate.sources.youtube_data_api import YoutubeDataApi

# Named, not __name__, which is `__main__` when the scheduler runs this (see `poll.py`).
logger = logging.getLogger("constellate.enrich")


def main() -> int:
    """Delete what has expired, then fetch what is due; returns 1 on a failure, else 0."""
    configure_logging()
    try:
        with SessionLocal() as session:
            logger.info("enrich: expired rows deleted: %d", delete_expired(session))
            if not settings.youtube_api_key:
                logger.info(
                    "enrich: %s: skipped, not set: CONSTELLATE_YOUTUBE_API_KEY", YoutubeDataApi.key
                )
                return 0
            summary = enrich(session, YoutubeDataApi(settings.youtube_api_key))
    except Exception:
        logger.exception("enrich: failed")
        return 1
    logger.info("enrich: %s: %s", YoutubeDataApi.key, summary)
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
