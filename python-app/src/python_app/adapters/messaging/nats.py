"""NATS implementation of ItemEventPublisher.

Mirrors golang-app/internal/adapter/messaging/nats.go.
"""

import uuid
from datetime import UTC, datetime

from nats.aio.client import Client as NatsClient

from python_app.domain import Item
from python_events import (
    Event,
    ItemCreatedData,
    ItemDeletedData,
    ItemUpdatedData,
    Subjects,
)

SOURCE = "python-app"


class NatsItemPublisher:
    """Publishes item domain events via NATS."""

    def __init__(self, conn: NatsClient) -> None:
        self._conn = conn

    async def _publish(self, subject: str, event: Event) -> None:
        await self._conn.publish(subject, event.model_dump_json().encode())

    async def publish_item_created(self, item: Item) -> None:
        event: Event[ItemCreatedData] = Event(
            id=str(uuid.uuid4()),
            type=Subjects.ITEM_CREATED,
            source=SOURCE,
            timestamp=datetime.now(UTC),
            data=ItemCreatedData(
                id=item.id,
                name=item.name,
                description=item.description,
                status=str(item.status),
                tags=item.tags,
            ),
        )
        await self._publish(Subjects.ITEM_CREATED, event)

    async def publish_item_updated(self, item: Item) -> None:
        event: Event[ItemUpdatedData] = Event(
            id=str(uuid.uuid4()),
            type=Subjects.ITEM_UPDATED,
            source=SOURCE,
            timestamp=datetime.now(UTC),
            data=ItemUpdatedData(
                id=item.id,
                name=item.name,
                description=item.description,
                status=str(item.status),
                tags=item.tags,
            ),
        )
        await self._publish(Subjects.ITEM_UPDATED, event)

    async def publish_item_deleted(self, item_id: str) -> None:
        event: Event[ItemDeletedData] = Event(
            id=str(uuid.uuid4()),
            type=Subjects.ITEM_DELETED,
            source=SOURCE,
            timestamp=datetime.now(UTC),
            data=ItemDeletedData(id=item_id),
        )
        await self._publish(Subjects.ITEM_DELETED, event)
