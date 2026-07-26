"""Ports (interfaces) of the order service hexagon.

Mirrors golang-app2/internal/service/service.go.
"""

from typing import Protocol

from python_app2.domain import ItemView, Order


class OrderRepository(Protocol):
    """Persistence port for orders.

    Implementations raise LookupError when an order does not exist.
    """

    async def create(self, order: Order) -> None: ...

    async def get_by_id(self, order_id: str) -> Order: ...

    async def list(self, offset: int, limit: int, status: str) -> tuple[list[Order], int]: ...

    async def update(self, order: Order) -> None: ...


class OrderEventPublisher(Protocol):
    """Event publishing port."""

    async def publish_order_created(self, order: Order) -> None: ...

    async def publish_order_updated(self, order: Order) -> None: ...

    async def publish_order_canceled(self, order: Order, reason: str) -> None: ...


class ItemServiceClient(Protocol):
    """Synchronous client port for the item service."""

    async def get_by_id(self, item_id: str) -> ItemView: ...
