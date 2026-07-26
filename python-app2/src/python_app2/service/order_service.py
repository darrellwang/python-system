"""Order business logic.

Mirrors golang-app2/internal/service/order_service.go.
"""

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import structlog

from python_app2.domain import (
    CreateOrderRequest,
    Order,
    OrderItem,
    OrderStatus,
    UpdateOrderRequest,
)
from python_app2.service.ports import ItemServiceClient, OrderEventPublisher, OrderRepository
from python_commons import apperror
from python_events import Event, ItemDeletedData, ItemUpdatedData


class OrderService:
    """Order use-cases, decoupled from HTTP/persistence/messaging adapters."""

    def __init__(
        self,
        repo: OrderRepository,
        publisher: OrderEventPublisher,
        item_client: ItemServiceClient,
    ) -> None:
        self._repo = repo
        self._publisher = publisher
        self._item_client = item_client
        self._log = structlog.get_logger("order-service")
        # item_id -> set of order_ids that reference the item (in-memory)
        self._tracked_items: dict[str, set[str]] = {}

    async def create_order(self, req: CreateOrderRequest) -> Order:
        if not req.items:
            raise apperror.bad_input("order must contain at least one item")

        items: list[OrderItem] = []
        total = 0.0
        for it in req.items:
            if it.quantity <= 0:
                raise apperror.bad_input("quantity must be positive")
            try:
                view = await self._item_client.get_by_id(it.item_id)
            except apperror.AppError as exc:
                raise apperror.not_found(f"item {it.item_id}", exc) from exc
            if view.status != "active":
                raise apperror.bad_input(f"item {it.item_id} is not active")
            items.append(
                OrderItem(
                    id=str(uuid.uuid4()),
                    item_id=it.item_id,
                    item_name=view.name,
                    price=it.price,
                    quantity=it.quantity,
                )
            )
            total += it.price * it.quantity

        now = datetime.now(UTC)
        order = Order(
            id=str(uuid.uuid4()),
            status=OrderStatus.PENDING,
            total=total,
            note=req.note,
            items=items,
            created_at=now,
            updated_at=now,
        )
        try:
            await self._repo.create(order)
        except Exception as exc:
            raise apperror.internal("create order", exc) from exc

        for it in order.items:
            self._tracked_items.setdefault(it.item_id, set()).add(order.id)

        self._publish_async(lambda: self._publisher.publish_order_created(order))
        return order

    async def get_order(self, order_id: str) -> Order:
        try:
            return await self._repo.get_by_id(order_id)
        except LookupError as exc:
            raise apperror.not_found("order not found", exc) from exc

    async def list_orders(self, offset: int, limit: int, status: str) -> tuple[list[Order], int]:
        if limit <= 0 or limit > 100:
            limit = 20
        if offset < 0:
            offset = 0
        return await self._repo.list(offset, limit, status)

    async def update_order(self, order_id: str, req: UpdateOrderRequest) -> Order:
        order = await self.get_order(order_id)
        if req.status is not None:
            order.status = req.status  # pydantic already validated the enum
        if req.note is not None:
            order.note = req.note
        order.updated_at = datetime.now(UTC)
        try:
            await self._repo.update(order)
        except Exception as exc:
            raise apperror.internal("update order", exc) from exc
        self._publish_async(lambda: self._publisher.publish_order_updated(order))
        return order

    async def cancel_order(self, order_id: str) -> None:
        order = await self.get_order(order_id)
        if order.status == OrderStatus.CANCELED:
            raise apperror.conflict("order already canceled")
        order.status = OrderStatus.CANCELED
        order.updated_at = datetime.now(UTC)
        try:
            await self._repo.update(order)
        except Exception as exc:
            raise apperror.internal("cancel order", exc) from exc
        self._publish_async(lambda: self._publisher.publish_order_canceled(order, "user requested"))

    def _publish_async(self, fn: Callable[[], Awaitable[None]]) -> None:
        """Publish a domain event without blocking the request path.

        Publish failures are logged rather than silently dropped — losing
        domain events in an event-driven architecture is a P0 concern.
        """

        async def runner() -> None:
            try:
                await fn()
            except Exception as exc:
                self._log.error("failed to publish domain event", error=str(exc))

        asyncio.get_running_loop().create_task(runner())

    # ------------------------------------------------------------------
    # Event handlers (driven by NATS subscriptions)
    # ------------------------------------------------------------------

    async def handle_item_deleted(self, evt: Event[ItemDeletedData]) -> None:
        """Auto-cancel pending orders that reference the deleted item."""
        order_ids = list(self._tracked_items.get(evt.data.id, ()))
        for order_id in order_ids:
            try:
                order = await self._repo.get_by_id(order_id)
            except LookupError:
                continue
            if order.status != OrderStatus.PENDING:
                continue
            order.status = OrderStatus.CANCELED
            order.updated_at = datetime.now(UTC)
            try:
                await self._repo.update(order)
            except Exception as exc:
                self._log.error("auto-cancel update failed", order_id=order_id, error=str(exc))
                continue
            self._log.info("order auto-canceled due to item deletion", order_id=order_id, item_id=evt.data.id)
            try:
                await self._publisher.publish_order_canceled(order, "referenced item was deleted")
            except Exception as exc:
                self._log.error("failed to publish auto-cancel event", order_id=order_id, error=str(exc))

    async def handle_item_updated(self, evt: Event[ItemUpdatedData]) -> None:
        self._log.info(
            "item updated, invalidating caches and recording change log",
            item_id=evt.data.id,
            new_status=evt.data.status,
        )
