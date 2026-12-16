"""Baseline: the database-wide extensions that the schema builds on.

Revision ID: 8fea99485e29
Revises:
Create Date: 2026-12-16 16:32:41.459168
"""

from collections.abc import Sequence

from alembic import op

revision: str = "8fea99485e29"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Trigram similarity for fuzzy search over transcripts; it ships with PostgreSQL.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
