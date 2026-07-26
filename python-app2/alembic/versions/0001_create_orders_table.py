"""create orders tables

Revision ID: 0001
Revises: None
Create Date: 2026-07-26

Same schema as golang-app2/db/migrations/001_create_orders_table.sql.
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
        CREATE TABLE IF NOT EXISTS orders (
            id          TEXT PRIMARY KEY,
            status      TEXT NOT NULL DEFAULT 'pending',
            total       DECIMAL(10, 2) NOT NULL DEFAULT 0,
            note        TEXT NOT NULL DEFAULT '',
            created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS order_items (
            id          TEXT PRIMARY KEY,
            order_id    TEXT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
            item_id     TEXT NOT NULL,
            item_name   TEXT NOT NULL,
            price       DECIMAL(10, 2) NOT NULL,
            quantity    INTEGER NOT NULL
        )
        """
    )
    op.execute("CREATE INDEX idx_orders_status ON orders(status)")
    op.execute("CREATE INDEX idx_orders_created_at ON orders(created_at)")
    op.execute("CREATE INDEX idx_order_items_order_id ON order_items(order_id)")
    op.execute("CREATE INDEX idx_order_items_item_id ON order_items(item_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS order_items")
    op.execute("DROP TABLE IF EXISTS orders")
