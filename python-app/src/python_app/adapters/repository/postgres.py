"""PostgreSQL implementation of ItemRepository (asyncpg, raw SQL).

Mirrors golang-app/internal/adapter/repository/postgres.go.
"""

from __future__ import annotations

import asyncpg

from python_app.domain import Item
from python_commons.outbox import OutboxEvent, insert_events


class ItemPostgresRepository:
    """ItemRepository backed by PostgreSQL."""

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def create(self, item: Item, outbox_events: list[OutboxEvent] | None = None) -> None:
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                """
                INSERT INTO items (id, name, description, status, price, tags, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)""",
                item.id,
                item.name,
                item.description,
                str(item.status),
                item.price,
                item.tags,
                item.created_at,
                item.updated_at,
            )
            await insert_events(conn, outbox_events or [])

    async def get_by_id(self, item_id: str) -> Item:
        query = "SELECT id, name, description, status, price, tags, created_at, updated_at FROM items WHERE id = $1"
        row = await self._pool.fetchrow(query, item_id)
        if row is None:
            raise LookupError(f"item {item_id}: not found")
        return _row_to_item(row)

    async def list(self, offset: int, limit: int, status: str) -> tuple[list[Item], int]:
        total = await self._pool.fetchval("SELECT COUNT(*) FROM items WHERE ($1 = '' OR status = $1)", status)
        rows = await self._pool.fetch(
            """
            SELECT id, name, description, status, price, tags, created_at, updated_at
            FROM items WHERE ($1 = '' OR status = $1)
            ORDER BY created_at DESC LIMIT $2 OFFSET $3""",
            status,
            limit,
            offset,
        )
        return [_row_to_item(row) for row in rows], int(total)

    async def update(self, item: Item, outbox_events: list[OutboxEvent] | None = None) -> None:
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                """
                UPDATE items SET name=$1, description=$2, status=$3, price=$4, tags=$5, updated_at=$6
                WHERE id=$7""",
                item.name,
                item.description,
                str(item.status),
                item.price,
                item.tags,
                item.updated_at,
                item.id,
            )
            await insert_events(conn, outbox_events or [])

    async def delete(self, item_id: str, outbox_events: list[OutboxEvent] | None = None) -> None:
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute("DELETE FROM items WHERE id=$1", item_id)
            await insert_events(conn, outbox_events or [])


def _row_to_item(row: asyncpg.Record) -> Item:
    return Item(
        id=row["id"],
        name=row["name"],
        description=row["description"],
        status=row["status"],
        price=float(row["price"]),
        tags=list(row["tags"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
