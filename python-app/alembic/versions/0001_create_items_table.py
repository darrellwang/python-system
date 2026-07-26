"""create items table

Revision ID: 0001
Revises: None
Create Date: 2026-07-26

Same schema as golang-app/db/migrations/001_create_items_table.sql.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS items (
            id          TEXT PRIMARY KEY,
            name        TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            status      TEXT NOT NULL DEFAULT 'active',
            tags        TEXT[] NOT NULL DEFAULT '{}',
            created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    op.execute("CREATE INDEX idx_items_name ON items(name)")
    op.execute("CREATE INDEX idx_items_status ON items(status)")
    op.execute("CREATE INDEX idx_items_created_at ON items(created_at)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS items")
