"""Ports (interfaces) of the item service hexagon.

Mirrors golang-app/internal/service/service.go. Adapters in
python_app.adapters implement these protocols.
"""

from __future__ import annotations

from typing import Protocol

from python_app.domain import Item
from python_commons.outbox import OutboxEvent


class ItemRepository(Protocol):
    """Persistence port for items.

    Implementations raise LookupError when an item does not exist.
    Mutations accept optional outbox events written in the same transaction.
    """

    async def create(self, item: Item, outbox_events: list[OutboxEvent] | None = None) -> None: ...

    async def get_by_id(self, item_id: str) -> Item: ...

    async def list(self, offset: int, limit: int, status: str) -> tuple[list[Item], int]: ...

    async def update(self, item: Item, outbox_events: list[OutboxEvent] | None = None) -> None: ...

    async def delete(self, item_id: str, outbox_events: list[OutboxEvent] | None = None) -> None: ...


class ItemEventPublisher(Protocol):
    """Builds outbox payloads for item domain events (published by OutboxRelay)."""

    def build_item_created(self, item: Item) -> OutboxEvent: ...

    def build_item_updated(self, item: Item) -> OutboxEvent: ...

    def build_item_deleted(self, item_id: str) -> OutboxEvent: ...
