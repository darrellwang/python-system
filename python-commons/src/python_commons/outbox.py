"""Transactional outbox helpers shared by services.

Domain writes and outbox inserts share one DB transaction; a background
relay publishes unpublished rows to NATS JetStream and marks them done.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

import asyncpg
import structlog
from nats.js import JetStreamContext

log = structlog.get_logger("outbox")


@dataclass(frozen=True, slots=True)
class OutboxEvent:
    """One pending domain event awaiting JetStream publication."""

    subject: str
    payload: bytes
    id: str | None = None

    def with_id(self) -> OutboxEvent:
        if self.id:
            return self
        return OutboxEvent(subject=self.subject, payload=self.payload, id=str(uuid.uuid4()))


async def insert_events(conn: asyncpg.Connection, events: list[OutboxEvent]) -> None:
    """Insert outbox rows on an existing connection (same TX as business write)."""
    if not events:
        return
    now = datetime.now(UTC)
    rows = []
    for event in events:
        evt = event.with_id()
        rows.append((evt.id, evt.subject, evt.payload, now))
    await conn.executemany(
        """
        INSERT INTO outbox_events (id, subject, payload, created_at)
        VALUES ($1, $2, $3, $4)
        """,
        rows,
    )


class OutboxRelay:
    """Poll the outbox and publish to JetStream until stopped."""

    def __init__(
        self,
        pool: asyncpg.Pool,
        js: JetStreamContext,
        *,
        poll_interval: float = 0.5,
        batch_size: int = 50,
    ) -> None:
        self._pool = pool
        self._js = js
        self._poll_interval = poll_interval
        self._batch_size = batch_size
        self._stopped = False

    def stop(self) -> None:
        self._stopped = True

    async def run(self) -> None:
        log.info("outbox relay started")
        while not self._stopped:
            try:
                await self._flush_once()
            except Exception as exc:
                log.error("outbox relay flush failed", error=str(exc))
            await asyncio.sleep(self._poll_interval)
        log.info("outbox relay stopped")

    async def _flush_once(self) -> None:
        async with self._pool.acquire() as conn, conn.transaction():
            rows = await conn.fetch(
                """
                SELECT id, subject, payload
                FROM outbox_events
                WHERE published_at IS NULL
                ORDER BY created_at
                LIMIT $1
                FOR UPDATE SKIP LOCKED
                """,
                self._batch_size,
            )
            if not rows:
                return
            published: list[str] = []
            for row in rows:
                try:
                    await self._js.publish(row["subject"], row["payload"])
                    published.append(row["id"])
                except Exception as exc:
                    log.error(
                        "outbox publish failed",
                        outbox_id=row["id"],
                        subject=row["subject"],
                        error=str(exc),
                    )
                    break
            if published:
                await conn.execute(
                    "UPDATE outbox_events SET published_at = $1 WHERE id = ANY($2)",
                    datetime.now(UTC),
                    published,
                )
                log.debug("outbox published", count=len(published))
