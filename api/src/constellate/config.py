"""Application settings, read from the environment.

All runtime configuration for the package lives here. The shared ``settings`` singleton
is the one place that knows how to reach the database; ``alembic/env.py`` reads it
rather than the ini file so there is exactly one source of truth.
"""

import uuid
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from ``CONSTELLATE_``-prefixed environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="CONSTELLATE_", extra="ignore")

    # 127.0.0.1 rather than localhost: on Windows, localhost resolves to ::1 first and
    # libpq waits out its whole connect timeout before falling back to IPv4.
    database_url: str = "postgresql+psycopg://constellate:constellate@127.0.0.1:5432/constellate"
    log_level: str = "INFO"
    # The one owner (docs/02-domain-model.md, section 8): stamped on every event, observation,
    # run and source at creation. Unset, a write path refuses to run, never stamping a made-up id.
    owner_id: uuid.UUID | None = None
    # The scrypt string `python -m constellate.sessions hash-password` prints. Unset, sign-in
    # refuses to run (services/auth.py); the password itself is never held.
    password_hash: SecretStr | None = None
    session_days: int = Field(default=30, gt=0)
    # False only for the development http origin; a cookie without Secure travels in clear.
    cookie_secure: bool = True
    # The zone that cuts the log into local days (docs/02-domain-model.md, section 8): one for
    # the whole log, so a heading and a bucket agree. A typo stops the process at start,
    # and so does a name of no place: Postgres reads CET as UTC+1 all year, Python does not.
    timezone: str = "UTC"

    # The owner's key for YouTube's Data API. Unset, `python -m constellate.enrich` asks nothing.
    youtube_api_key: SecretStr | None = None

    @field_validator("timezone")
    @classmethod
    def _known_zone(cls, name: str) -> str:
        # Before the lookup: whether a machine knows CET at all depends on its zone files.
        if name != "UTC" and "/" not in name:
            raise ValueError(f"{name!r} names no place; use UTC or a form like Europe/Berlin")
        try:
            ZoneInfo(name)
        except (KeyError, ValueError, OSError):
            raise ValueError(f"{name!r} is not an IANA time zone") from None
        return name


settings = Settings()
