"""What ``/sources`` shows: each source, when it last worked and how its recent runs went."""

from typing import Any

from sqlalchemy.orm import Session

from constellate.repos.sources import SourceStatus, source_statuses

#: How many of a source's latest runs a status carries. An export is about fifteen files and each
#: file is a run, so a whole import fits.
RECENT_RUNS = 30

# The ingestion service stores its counters as integers and one nested "dropped" mapping of
# reason to count; a running run has neither.
_DROPPED = "dropped"


def statuses(s: Session) -> list[SourceStatus]:
    """Return every source with its latest runs, by key."""
    return source_statuses(s, runs=RECENT_RUNS)


def split_counts(counts: dict[str, Any] | None) -> tuple[dict[str, int], dict[str, int]]:
    """Separate a run's counters from its dropped-by-reason; anything else is left out."""
    counts = counts or {}
    dropped = counts.get(_DROPPED)
    return (
        {k: v for k, v in counts.items() if k != _DROPPED and type(v) is int},
        {k: v for k, v in dropped.items() if type(v) is int} if isinstance(dropped, dict) else {},
    )
