"""add outbox_events and order_items.item_id index

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-26
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS outbox_events (
            id            TEXT PRIMARY KEY,
            subject       TEXT NOT NULL,
            payload       BYTEA NOT NULL,
            created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            published_at  TIMESTAMPTZ
        )
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_outbox_unpublished
        ON outbox_events (created_at)
        WHERE published_at IS NULL
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS idx_order_items_item_id ON order_items(item_id)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_order_items_item_id")
    op.execute("DROP INDEX IF EXISTS idx_outbox_unpublished")
    op.execute("DROP TABLE IF EXISTS outbox_events")
