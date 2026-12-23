"""Delete everything Last.fm put into the log: ``python -m constellate.forget lastfm-scrobbles``.

Its terms require that at once when the Pro account or the agreement ends
(``docs/02-domain-model.md`` §4). A play another source also saw stays, without what Last.fm said
of it; the others return with the next Spotify export.
"""

import argparse
import sys
from collections.abc import Sequence

from constellate.config import settings
from constellate.db import SessionLocal
from constellate.domain.streams import Stream
from constellate.services.retention import forget_lastfm


def main(argv: Sequence[str] | None = None) -> int:
    """Delete it all; returns 1, with nothing deleted, while a poll would bring it back."""
    parser = argparse.ArgumentParser(prog="python -m constellate.forget")
    parser.add_argument(
        "source", choices=[str(Stream.LASTFM_SCROBBLES)], help="the source to delete, spelled out"
    )
    parser.parse_args(argv)
    if settings.lastfm_api_key:
        print(
            "CONSTELLATE_LASTFM_API_KEY is still set, so the next poll would bring the scrobbles "
            "back. Remove it first.",
            file=sys.stderr,
        )
        return 1
    with SessionLocal() as session:
        print(f"Deleted {forget_lastfm(session)} scrobble(s) and all that was made from them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
