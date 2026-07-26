"""PostgreSQL implementation of OrderRepository (asyncpg, raw SQL).

Mirrors golang-app2/internal/adapter/repository/postgres.go.
"""

from __future__ import annotations

import asyncpg

from python_app2.domain import Order, OrderItem
from python_commons.outbox import OutboxEvent, insert_events


class OrderPostgresRepository:
    """OrderRepository backed by PostgreSQL."""

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def create(self, order: Order, outbox_events: list[OutboxEvent] | None = None) -> None:
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                """
                INSERT INTO orders (id, status, total, note, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6)""",
                order.id,
                str(order.status),
                order.total,
                order.note,
                order.created_at,
                order.updated_at,
            )
            await conn.executemany(
                """
                INSERT INTO order_items (id, order_id, item_id, item_name, price, quantity)
                VALUES ($1, $2, $3, $4, $5, $6)""",
                [(it.id, order.id, it.item_id, it.item_name, it.price, it.quantity) for it in order.items],
            )
            await insert_events(conn, outbox_events or [])

    async def get_by_id(self, order_id: str) -> Order:
        row = await self._pool.fetchrow(
            "SELECT id, status, total, note, created_at, updated_at FROM orders WHERE id = $1",
            order_id,
        )
        if row is None:
            raise LookupError(f"order {order_id}: not found")
        items = await self._fetch_items([order_id])
        return _row_to_order(row, items.get(order_id, []))

    async def list(self, offset: int, limit: int, status: str) -> tuple[list[Order], int]:
        total = await self._pool.fetchval("SELECT COUNT(*) FROM orders WHERE ($1 = '' OR status = $1)", status)
        rows = await self._pool.fetch(
            """
            SELECT id, status, total, note, created_at, updated_at
            FROM orders WHERE ($1 = '' OR status = $1)
            ORDER BY created_at DESC LIMIT $2 OFFSET $3""",
            status,
            limit,
            offset,
        )
        items = await self._fetch_items([row["id"] for row in rows])
        return [_row_to_order(row, items.get(row["id"], [])) for row in rows], int(total)

    async def update(self, order: Order, outbox_events: list[OutboxEvent] | None = None) -> None:
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE orders SET status=$1, total=$2, note=$3, updated_at=$4 WHERE id=$5",
                str(order.status),
                order.total,
                order.note,
                order.updated_at,
                order.id,
            )
            await insert_events(conn, outbox_events or [])

    async def list_pending_ids_by_item_id(self, item_id: str) -> list[str]:
        rows = await self._pool.fetch(
            """
            SELECT DISTINCT o.id
            FROM orders o
            JOIN order_items oi ON oi.order_id = o.id
            WHERE oi.item_id = $1 AND o.status = 'pending'
            """,
            item_id,
        )
        return [row["id"] for row in rows]

    async def _fetch_items(self, order_ids: list[str]) -> dict[str, list[OrderItem]]:
        if not order_ids:
            return {}
        rows = await self._pool.fetch(
            """
            SELECT id, order_id, item_id, item_name, price, quantity
            FROM order_items WHERE order_id = ANY($1)""",
            order_ids,
        )
        items: dict[str, list[OrderItem]] = {}
        for row in rows:
            items.setdefault(row["order_id"], []).append(
                OrderItem(
                    id=row["id"],
                    item_id=row["item_id"],
                    item_name=row["item_name"],
                    price=float(row["price"]),
                    quantity=row["quantity"],
                )
            )
        return items


def _row_to_order(row: asyncpg.Record, items: list[OrderItem]) -> Order:
    return Order(
        id=row["id"],
        status=row["status"],
        total=float(row["total"]),
        note=row["note"],
        items=items,
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
