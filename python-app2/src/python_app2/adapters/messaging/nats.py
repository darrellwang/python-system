"""NATS implementation of OrderEventPublisher.

Mirrors golang-app2/internal/adapter/messaging/nats.go.
"""

import uuid
from datetime import UTC, datetime

from nats.aio.client import Client as NatsClient

from python_app2.domain import Order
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
    """Publishes order domain events via NATS."""

    def __init__(self, conn: NatsClient) -> None:
        self._conn = conn

    async def _publish(self, subject: str, event: Event) -> None:
        await self._conn.publish(subject, event.model_dump_json().encode())

    async def publish_order_created(self, order: Order) -> None:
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
        await self._publish(Subjects.ORDER_CREATED, event)

    async def publish_order_updated(self, order: Order) -> None:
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
        await self._publish(Subjects.ORDER_UPDATED, event)

    async def publish_order_canceled(self, order: Order, reason: str) -> None:
        event: Event[OrderCanceledData] = Event(
            id=str(uuid.uuid4()),
            type=Subjects.ORDER_CANCELED,
            source=SOURCE,
            timestamp=datetime.now(UTC),
            data=OrderCanceledData(id=order.id, reason=reason),
        )
        await self._publish(Subjects.ORDER_CANCELED, event)
