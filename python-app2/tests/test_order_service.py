"""Unit tests for OrderService with in-memory fakes (no DB / NATS / HTTP).

Mirrors golang-app2/internal/service/order_service_test.go.
"""

import asyncio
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
from python_events import Event, ItemDeletedData

ACTIVE_ITEM = ItemView(id="item-1", name="widget", description="d", status="active", tags=[])


class FakeOrderRepository:
    def __init__(self) -> None:
        self.orders: dict[str, Order] = {}

    async def create(self, order: Order) -> None:
        self.orders[order.id] = order

    async def get_by_id(self, order_id: str) -> Order:
        if order_id not in self.orders:
            raise LookupError(f"order {order_id}: not found")
        return self.orders[order_id]

    async def list(self, offset: int, limit: int, status: str) -> tuple[list[Order], int]:
        filtered = [o for o in self.orders.values() if not status or str(o.status) == status]
        return filtered[offset : offset + limit], len(filtered)

    async def update(self, order: Order) -> None:
        self.orders[order.id] = order


class FakePublisher:
    def __init__(self) -> None:
        self.created: list[Order] = []
        self.updated: list[Order] = []
        self.canceled: list[tuple[Order, str]] = []

    async def publish_order_created(self, order: Order) -> None:
        self.created.append(order)

    async def publish_order_updated(self, order: Order) -> None:
        self.updated.append(order)

    async def publish_order_canceled(self, order: Order, reason: str) -> None:
        self.canceled.append((order, reason))


class FakeItemClient:
    def __init__(self, items: dict[str, ItemView] | None = None) -> None:
        self.items = items if items is not None else {ACTIVE_ITEM.id: ACTIVE_ITEM}

    async def get_by_id(self, item_id: str) -> ItemView:
        if item_id not in self.items:
            raise apperror.not_found("item not found")
        return self.items[item_id]


async def _drain_tasks() -> None:
    await asyncio.sleep(0)
    await asyncio.sleep(0)


@pytest.fixture
def repo() -> FakeOrderRepository:
    return FakeOrderRepository()


@pytest.fixture
def publisher() -> FakePublisher:
    return FakePublisher()


@pytest.fixture
def svc(repo: FakeOrderRepository, publisher: FakePublisher) -> OrderService:
    return OrderService(repo, publisher, FakeItemClient())


def _req(item_id: str = ACTIVE_ITEM.id, quantity: int = 2, price: float = 9.99) -> CreateOrderRequest:
    return CreateOrderRequest(note="test", items=[CreateOrderItemReq(item_id=item_id, quantity=quantity, price=price)])


async def test_create_order_success(svc: OrderService, publisher: FakePublisher) -> None:
    order = await svc.create_order(_req())
    assert str(order.status) == "pending"
    assert order.total == pytest.approx(19.98)
    assert order.items[0].item_name == "widget"
    await _drain_tasks()
    assert len(publisher.created) == 1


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
    inactive = ItemView(id="item-2", name="old", description="", status="archived", tags=[])
    svc = OrderService(repo, publisher, FakeItemClient({"item-2": inactive}))
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.create_order(_req(item_id="item-2"))
    assert exc_info.value.status_code == 400


async def test_cancel_order(svc: OrderService, publisher: FakePublisher) -> None:
    order = await svc.create_order(_req())
    await svc.cancel_order(order.id)
    assert str((await svc.get_order(order.id)).status) == "canceled"
    await _drain_tasks()
    assert publisher.canceled[0][1] == "user requested"


async def test_cancel_order_twice_conflicts(svc: OrderService) -> None:
    order = await svc.create_order(_req())
    await svc.cancel_order(order.id)
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.cancel_order(order.id)
    assert exc_info.value.status_code == 409


async def test_update_order_status(svc: OrderService, publisher: FakePublisher) -> None:
    order = await svc.create_order(_req())
    updated = await svc.update_order(order.id, UpdateOrderRequest(status=OrderStatus.CONFIRMED))
    assert str(updated.status) == "confirmed"
    await _drain_tasks()
    assert len(publisher.updated) == 1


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
