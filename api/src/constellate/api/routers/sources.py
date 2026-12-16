"""Where the log's records come from, and how the last runs went."""

import datetime as dt
import uuid

from fastapi import APIRouter
from pydantic import BaseModel, Field

from constellate.api.deps import SessionDep
from constellate.api.errors import RESPONSES
from constellate.config import settings
from constellate.models import RunOutcome
from constellate.services import source_status

router = APIRouter(tags=["sources"], responses=RESPONSES)


class RunOut(BaseModel):
    """One run of a source."""

    id: uuid.UUID
    started_at: dt.datetime
    finished_at: dt.datetime | None = Field(description="Null while the run is going")
    outcome: RunOutcome | None = Field(description="Null while the run is going")
    counts: dict[str, int] = Field(description="What the run counted; empty while it goes")
    dropped: dict[str, int] = Field(description="Records it dropped, by reason")
    error: str | None


class SourceStatus(BaseModel):
    """A source and its latest runs."""

    key: str
    service: str
    last_success_at: dt.datetime | None = Field(
        description="When a run last ended ok; may be older than every recent run"
    )
    last_run: RunOut | None = Field(description="The newest run, null for a source never run")
    recent_runs: list[RunOut] = Field(
        description=f"Up to {source_status.RECENT_RUNS} runs, newest first"
    )


class SourcesResponse(BaseModel):
    """Every source, by key."""

    timezone: str = Field(description="The IANA zone the owner reads these times in")
    items: list[SourceStatus]


@router.get("/sources")
def list_sources(session: SessionDep) -> SourcesResponse:
    """Each source with when it last succeeded and how its recent runs went."""
    items = []
    for status in source_status.statuses(session):
        runs = []
        for run in status.recent_runs:
            counts, dropped = source_status.split_counts(run.counts)
            runs.append(
                RunOut(
                    id=run.id,
                    started_at=run.started_at,
                    finished_at=run.finished_at,
                    outcome=run.outcome,
                    counts=counts,
                    dropped=dropped,
                    error=run.error,
                )
            )
        items.append(
            SourceStatus(
                key=status.source.key,
                service=status.source.service,
                last_success_at=status.last_success_at,
                last_run=runs[0] if runs else None,
                recent_runs=runs,
            )
        )
    return SourcesResponse(timezone=settings.timezone, items=items)
