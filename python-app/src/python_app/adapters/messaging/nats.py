"""Builds item domain events for the transactional outbox.

Events are persisted with the business write and relayed to JetStream.
"""

import uuid
from datetime import UTC, datetime

from python_app.domain import Item
from python_commons.outbox import OutboxEvent
from python_events import (
    Event,
    ItemCreatedData,
    ItemDeletedData,
    ItemUpdatedData,
    Subjects,
)

SOURCE = "python-app"


class NatsItemPublisher:
    """Builds outbox payloads for item domain events."""

    def build_item_created(self, item: Item) -> OutboxEvent:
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
                price=item.price,
                tags=item.tags,
            ),
        )
        return OutboxEvent(subject=Subjects.ITEM_CREATED, payload=event.model_dump_json().encode(), id=event.id)

    def build_item_updated(self, item: Item) -> OutboxEvent:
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
                price=item.price,
                tags=item.tags,
            ),
        )
        return OutboxEvent(subject=Subjects.ITEM_UPDATED, payload=event.model_dump_json().encode(), id=event.id)

    def build_item_deleted(self, item_id: str) -> OutboxEvent:
        event: Event[ItemDeletedData] = Event(
            id=str(uuid.uuid4()),
            type=Subjects.ITEM_DELETED,
            source=SOURCE,
            timestamp=datetime.now(UTC),
            data=ItemDeletedData(id=item_id),
        )
        return OutboxEvent(subject=Subjects.ITEM_DELETED, payload=event.model_dump_json().encode(), id=event.id)
