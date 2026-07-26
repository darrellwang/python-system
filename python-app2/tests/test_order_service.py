"""Unit tests for OrderService with in-memory fakes (no DB / NATS / HTTP)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from python_app2.domain import (
    CreateOrderItemReq,
    CreateOrderRequest,
    ItemView,
    Order,
    OrderStatus,
    UpdateOrderRequest,
)
from python_app2.service import OrderService
from python_commons import apperror
from python_commons.outbox import OutboxEvent
from python_events import Event, ItemDeletedData

ACTIVE_ITEM = ItemView(id="item-1", name="widget", description="d", status="active", price=9.99, tags=[])


class FakeOrderRepository:
    def __init__(self) -> None:
        self.orders: dict[str, Order] = {}
        self.outbox: list[OutboxEvent] = []

    async def create(self, order: Order, outbox_events: list[OutboxEvent] | None = None) -> None:
        self.orders[order.id] = order
        self.outbox.extend(outbox_events or [])

    async def get_by_id(self, order_id: str) -> Order:
        if order_id not in self.orders:
            raise LookupError(f"order {order_id}: not found")
        return self.orders[order_id]

    async def list(self, offset: int, limit: int, status: str) -> tuple[list[Order], int]:
        filtered = [o for o in self.orders.values() if not status or str(o.status) == status]
        return filtered[offset : offset + limit], len(filtered)

    async def update(self, order: Order, outbox_events: list[OutboxEvent] | None = None) -> None:
        self.orders[order.id] = order
        self.outbox.extend(outbox_events or [])

    async def list_pending_ids_by_item_id(self, item_id: str) -> list[str]:
        return [
            o.id
            for o in self.orders.values()
            if str(o.status) == "pending" and any(it.item_id == item_id for it in o.items)
        ]


class FakePublisher:
    def build_order_created(self, order: Order) -> OutboxEvent:
        return OutboxEvent(subject="order.created", payload=order.id.encode(), id=f"c-{order.id}")

    def build_order_updated(self, order: Order) -> OutboxEvent:
        return OutboxEvent(subject="order.updated", payload=order.id.encode(), id=f"u-{order.id}")

    def build_order_canceled(self, order: Order, reason: str) -> OutboxEvent:
        return OutboxEvent(subject="order.canceled", payload=reason.encode(), id=f"x-{order.id}")


class FakeItemClient:
    def __init__(self, items: dict[str, ItemView] | None = None) -> None:
        self.items = items if items is not None else {ACTIVE_ITEM.id: ACTIVE_ITEM}

    async def get_by_id(self, item_id: str) -> ItemView:
        if item_id not in self.items:
            raise apperror.not_found("item not found")
        return self.items[item_id]


@pytest.fixture
def repo() -> FakeOrderRepository:
    return FakeOrderRepository()


@pytest.fixture
def publisher() -> FakePublisher:
    return FakePublisher()


@pytest.fixture
def svc(repo: FakeOrderRepository, publisher: FakePublisher) -> OrderService:
    return OrderService(repo, publisher, FakeItemClient())


def _req(item_id: str = ACTIVE_ITEM.id, quantity: int = 2) -> CreateOrderRequest:
    return CreateOrderRequest(note="test", items=[CreateOrderItemReq(item_id=item_id, quantity=quantity)])


async def test_create_order_success(svc: OrderService, repo: FakeOrderRepository) -> None:
    order = await svc.create_order(_req())
    assert str(order.status) == "pending"
    assert order.total == pytest.approx(19.98)
    assert order.items[0].item_name == "widget"
    assert order.items[0].price == pytest.approx(9.99)
    assert any(e.subject == "order.created" for e in repo.outbox)


async def test_create_order_uses_catalog_price_not_client(svc: OrderService) -> None:
    """Regression: price must come from Item service, never the client payload."""
    order = await svc.create_order(_req(quantity=1))
    assert order.items[0].price == pytest.approx(ACTIVE_ITEM.price)


async def test_create_order_requires_items(svc: OrderService) -> None:
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.create_order(CreateOrderRequest(note="x", items=[]))
    assert exc_info.value.status_code == 400


async def test_create_order_rejects_nonpositive_quantity(svc: OrderService) -> None:
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.create_order(_req(quantity=0))
    assert exc_info.value.status_code == 400


async def test_create_order_item_not_found(svc: OrderService) -> None:
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.create_order(_req(item_id="missing"))
    assert exc_info.value.status_code == 404


async def test_create_order_item_not_active(repo: FakeOrderRepository, publisher: FakePublisher) -> None:
    inactive = ItemView(id="item-2", name="old", description="", status="archived", price=1.0, tags=[])
    svc = OrderService(repo, publisher, FakeItemClient({"item-2": inactive}))
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.create_order(_req(item_id="item-2"))
    assert exc_info.value.status_code == 400


async def test_cancel_order(svc: OrderService, repo: FakeOrderRepository) -> None:
    order = await svc.create_order(_req())
    await svc.cancel_order(order.id)
    assert str((await svc.get_order(order.id)).status) == "canceled"
    assert any(e.subject == "order.canceled" for e in repo.outbox)


async def test_cancel_order_twice_conflicts(svc: OrderService) -> None:
    order = await svc.create_order(_req())
    await svc.cancel_order(order.id)
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.cancel_order(order.id)
    assert exc_info.value.status_code == 409


async def test_update_order_status(svc: OrderService, repo: FakeOrderRepository) -> None:
    order = await svc.create_order(_req())
    updated = await svc.update_order(order.id, UpdateOrderRequest(status=OrderStatus.CONFIRMED))
    assert str(updated.status) == "confirmed"
    assert any(e.subject == "order.updated" for e in repo.outbox)


async def test_item_deleted_auto_cancels_pending_orders(svc: OrderService) -> None:
    order = await svc.create_order(_req())
    evt = Event[ItemDeletedData](
        id="e1",
        type="item.deleted",
        source="test",
        timestamp=datetime.now(UTC),
        data=ItemDeletedData(id=ACTIVE_ITEM.id),
    )
    await svc.handle_item_deleted(evt)
    assert str((await svc.get_order(order.id)).status) == "canceled"


async def test_item_deleted_ignores_non_pending(svc: OrderService) -> None:
    order = await svc.create_order(_req())
    await svc.update_order(order.id, UpdateOrderRequest(status=OrderStatus.CONFIRMED))
    evt = Event[ItemDeletedData](
        id="e1",
        type="item.deleted",
        source="test",
        timestamp=datetime.now(UTC),
        data=ItemDeletedData(id=ACTIVE_ITEM.id),
    )
    await svc.handle_item_deleted(evt)
    assert str((await svc.get_order(order.id)).status) == "confirmed"
