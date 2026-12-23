"""One poll of a source, never two at once."""

from sqlalchemy.orm import Session

from constellate.repos.sources import run_lock
from constellate.services.ingest import RunSummary, ingest
from constellate.services.sources import SourceAdapter


def poll_once(session: Session, adapter: SourceAdapter) -> RunSummary | None:
    """Ingest what the source has; None, at once and with no run row, if another run is at it."""
    with run_lock(session, adapter.key) as free:
        return ingest(session, adapter) if free else None
