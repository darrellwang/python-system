"""Ports (interfaces) of the item service hexagon.

Mirrors golang-app/internal/service/service.go. Adapters in
python_app.adapters implement these protocols.
"""

from typing import Protocol

from python_app.domain import Item


class ItemRepository(Protocol):
    """Persistence port for items.

    Implementations raise LookupError when an item does not exist.
    """

    async def create(self, item: Item) -> None: ...

    async def get_by_id(self, item_id: str) -> Item: ...

    async def list(self, offset: int, limit: int, status: str) -> tuple[list[Item], int]: ...

    async def update(self, item: Item) -> None: ...

    async def delete(self, item_id: str) -> None: ...


class ItemEventPublisher(Protocol):
    """Event publishing port."""

    async def publish_item_created(self, item: Item) -> None: ...

    async def publish_item_updated(self, item: Item) -> None: ...

    async def publish_item_deleted(self, item_id: str) -> None: ...
