"""Builds order domain events for the transactional outbox.

Events are persisted with the business write and relayed to JetStream.
"""

import uuid
from datetime import UTC, datetime

from python_app2.domain import Order
from python_commons.outbox import OutboxEvent
from python_events import (
    Event,
    OrderCanceledData,
    OrderCreatedData,
    OrderItem,
    OrderUpdatedData,
    Subjects,
)

SOURCE = "python-app2"


def _event_items(order: Order) -> list[OrderItem]:
    return [
        OrderItem(item_id=it.item_id, item_name=it.item_name, price=it.price, quantity=it.quantity)
        for it in order.items
    ]


class NatsOrderPublisher:
    """Builds outbox payloads for order domain events."""

    def build_order_created(self, order: Order) -> OutboxEvent:
        event: Event[OrderCreatedData] = Event(
            id=str(uuid.uuid4()),
            type=Subjects.ORDER_CREATED,
            source=SOURCE,
            timestamp=datetime.now(UTC),
            data=OrderCreatedData(
                id=order.id,
                items=_event_items(order),
                total=order.total,
                status=str(order.status),
            ),
        )
        return OutboxEvent(subject=Subjects.ORDER_CREATED, payload=event.model_dump_json().encode(), id=event.id)

    def build_order_updated(self, order: Order) -> OutboxEvent:
        event: Event[OrderUpdatedData] = Event(
            id=str(uuid.uuid4()),
            type=Subjects.ORDER_UPDATED,
            source=SOURCE,
            timestamp=datetime.now(UTC),
            data=OrderUpdatedData(
                id=order.id,
                items=_event_items(order),
                total=order.total,
                status=str(order.status),
            ),
        )
        return OutboxEvent(subject=Subjects.ORDER_UPDATED, payload=event.model_dump_json().encode(), id=event.id)

    def build_order_canceled(self, order: Order, reason: str) -> OutboxEvent:
        event: Event[OrderCanceledData] = Event(
            id=str(uuid.uuid4()),
            type=Subjects.ORDER_CANCELED,
            source=SOURCE,
            timestamp=datetime.now(UTC),
            data=OrderCanceledData(id=order.id, reason=reason),
        )
        return OutboxEvent(subject=Subjects.ORDER_CANCELED, payload=event.model_dump_json().encode(), id=event.id)
