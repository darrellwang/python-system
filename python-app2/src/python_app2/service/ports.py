"""Ports (interfaces) of the order service hexagon.

Mirrors golang-app2/internal/service/service.go.
"""

from __future__ import annotations

from typing import Protocol

from python_app2.domain import ItemView, Order
from python_commons.outbox import OutboxEvent


class OrderRepository(Protocol):
    """Persistence port for orders.

    Implementations raise LookupError when an order does not exist.
    Mutations accept optional outbox events written in the same transaction.
    """

    async def create(self, order: Order, outbox_events: list[OutboxEvent] | None = None) -> None: ...

    async def get_by_id(self, order_id: str) -> Order: ...

    async def list(self, offset: int, limit: int, status: str) -> tuple[list[Order], int]: ...

    async def update(self, order: Order, outbox_events: list[OutboxEvent] | None = None) -> None: ...

    async def list_pending_ids_by_item_id(self, item_id: str) -> list[str]: ...


class OrderEventPublisher(Protocol):
    """Builds outbox payloads for order domain events (published by OutboxRelay)."""

    def build_order_created(self, order: Order) -> OutboxEvent: ...

    def build_order_updated(self, order: Order) -> OutboxEvent: ...

    def build_order_canceled(self, order: Order, reason: str) -> OutboxEvent: ...


class ItemServiceClient(Protocol):
    """Synchronous client port for the item service."""

    async def get_by_id(self, item_id: str) -> ItemView: ...
