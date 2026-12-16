"""Stored sign-in sessions: ``auth_session``.

Revision ID: 0003_auth_session
Revises: 0002_core_log
Create Date: 2026-12-16

One table (ADR-0004). The downgrade just drops it: a session row is worth nothing once gone,
and everyone signs in again.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_auth_session"
down_revision: str | None = "0002_core_log"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "auth_session",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_session")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_auth_session_token_hash")),
    )
    op.create_index(op.f("ix_auth_session_owner_id"), "auth_session", ["owner_id"])


def downgrade() -> None:
    op.drop_table("auth_session")
