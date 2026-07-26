"""Item business logic.

Mirrors golang-app/internal/service/item_service.go.
"""

import uuid
from datetime import UTC, datetime

import structlog

from python_app.domain import CreateItemRequest, Item, ItemStatus, UpdateItemRequest
from python_app.service.ports import ItemEventPublisher, ItemRepository
from python_commons import apperror
from python_events import (
    Event,
    GetItemRequest,
    GetItemResponse,
    ItemCreatedData,
    OrderCreatedData,
)


class ItemService:
    """Item use-cases, decoupled from HTTP/persistence/messaging adapters."""

    def __init__(self, repo: ItemRepository, publisher: ItemEventPublisher) -> None:
        self._repo = repo
        self._publisher = publisher
        self._log = structlog.get_logger("item-service")

    async def create_item(self, req: CreateItemRequest) -> Item:
        if not req.name:
            raise apperror.bad_input("name is required")
        if req.price < 0:
            raise apperror.bad_input("price must be non-negative")
        now = datetime.now(UTC)
        item = Item(
            id=str(uuid.uuid4()),
            name=req.name,
            description=req.description,
            status=ItemStatus.ACTIVE,
            price=req.price,
            tags=req.tags,
            created_at=now,
            updated_at=now,
        )
        try:
            await self._repo.create(item, [self._publisher.build_item_created(item)])
        except Exception as exc:
            raise apperror.internal("create item", exc) from exc
        return item

    async def get_item(self, item_id: str) -> Item:
        try:
            return await self._repo.get_by_id(item_id)
        except LookupError as exc:
            raise apperror.not_found("item not found", exc) from exc

    async def list_items(self, offset: int, limit: int, status: str) -> tuple[list[Item], int]:
        if limit <= 0 or limit > 100:
            limit = 20
        if offset < 0:
            offset = 0
        return await self._repo.list(offset, limit, status)

    async def update_item(self, item_id: str, req: UpdateItemRequest) -> Item:
        item = await self.get_item(item_id)
        if req.name is not None:
            item.name = req.name
        if req.description is not None:
            item.description = req.description
        if req.status is not None:
            item.status = req.status
        if req.price is not None:
            if req.price < 0:
                raise apperror.bad_input("price must be non-negative")
            item.price = req.price
        if req.tags is not None:
            item.tags = req.tags
        item.updated_at = datetime.now(UTC)
        try:
            await self._repo.update(item, [self._publisher.build_item_updated(item)])
        except Exception as exc:
            raise apperror.internal("update item", exc) from exc
        return item

    async def delete_item(self, item_id: str) -> None:
        await self.get_item(item_id)  # raises not_found when absent
        try:
            await self._repo.delete(item_id, [self._publisher.build_item_deleted(item_id)])
        except Exception as exc:
            raise apperror.internal("delete item", exc) from exc

    # ------------------------------------------------------------------
    # Event handlers (driven by NATS JetStream subscriptions)
    # ------------------------------------------------------------------

    async def handle_order_created(self, evt: Event[OrderCreatedData]) -> None:
        """Observe which items are referenced by new orders."""
        self._log.info("order received, recording item references", order_id=evt.data.id, items=len(evt.data.items))
        for it in evt.data.items:
            self._log.debug("item referenced", item_id=it.item_id, order_id=evt.data.id)

    async def handle_get_item_by_id(self, req: GetItemRequest) -> GetItemResponse:
        """Request-reply handler for item.get_by_id (Core NATS)."""
        item = await self.get_item(req.id)
        return GetItemResponse(
            id=item.id,
            name=item.name,
            description=item.description,
            status=str(item.status),
            price=item.price,
            tags=item.tags,
        )

    async def handle_external_create(self, evt: Event[ItemCreatedData]) -> None:
        """Handle item.created events from external systems."""
        self._log.info("external item.create received", item_id=evt.data.id, name=evt.data.name)
