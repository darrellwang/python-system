"""Unit tests for ItemService with in-memory fakes (no DB / NATS needed)."""

from __future__ import annotations

import pytest

from python_app.domain import CreateItemRequest, Item, UpdateItemRequest
from python_app.service import ItemService
from python_commons import apperror
from python_commons.outbox import OutboxEvent


class FakeItemRepository:
    def __init__(self) -> None:
        self.items: dict[str, Item] = {}
        self.outbox: list[OutboxEvent] = []

    async def create(self, item: Item, outbox_events: list[OutboxEvent] | None = None) -> None:
        self.items[item.id] = item
        self.outbox.extend(outbox_events or [])

    async def get_by_id(self, item_id: str) -> Item:
        if item_id not in self.items:
            raise LookupError(f"item {item_id}: not found")
        return self.items[item_id]

    async def list(self, offset: int, limit: int, status: str) -> tuple[list[Item], int]:
        filtered = [i for i in self.items.values() if not status or str(i.status) == status]
        return filtered[offset : offset + limit], len(filtered)

    async def update(self, item: Item, outbox_events: list[OutboxEvent] | None = None) -> None:
        self.items[item.id] = item
        self.outbox.extend(outbox_events or [])

    async def delete(self, item_id: str, outbox_events: list[OutboxEvent] | None = None) -> None:
        self.items.pop(item_id, None)
        self.outbox.extend(outbox_events or [])


class FakePublisher:
    def build_item_created(self, item: Item) -> OutboxEvent:
        return OutboxEvent(subject="item.created", payload=item.id.encode(), id=f"c-{item.id}")

    def build_item_updated(self, item: Item) -> OutboxEvent:
        return OutboxEvent(subject="item.updated", payload=item.id.encode(), id=f"u-{item.id}")

    def build_item_deleted(self, item_id: str) -> OutboxEvent:
        return OutboxEvent(subject="item.deleted", payload=item_id.encode(), id=f"d-{item_id}")


@pytest.fixture
def repo() -> FakeItemRepository:
    return FakeItemRepository()


@pytest.fixture
def publisher() -> FakePublisher:
    return FakePublisher()


@pytest.fixture
def svc(repo: FakeItemRepository, publisher: FakePublisher) -> ItemService:
    return ItemService(repo, publisher)


async def test_create_item_success(svc: ItemService, repo: FakeItemRepository) -> None:
    item = await svc.create_item(CreateItemRequest(name="widget", description="d", price=9.99, tags=["t1"]))
    assert item.id
    assert str(item.status) == "active"
    assert item.price == pytest.approx(9.99)
    assert len(repo.outbox) == 1
    assert repo.outbox[0].subject == "item.created"


async def test_create_item_requires_name(svc: ItemService) -> None:
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.create_item(CreateItemRequest(name="", price=1.0))
    assert exc_info.value.status_code == 400


async def test_create_item_rejects_negative_price(svc: ItemService) -> None:
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.create_item(CreateItemRequest(name="x", price=-1))
    assert exc_info.value.status_code == 400


async def test_get_item_not_found(svc: ItemService) -> None:
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.get_item("missing")
    assert exc_info.value.status_code == 404


async def test_update_item_partial(svc: ItemService, repo: FakeItemRepository) -> None:
    item = await svc.create_item(CreateItemRequest(name="widget", price=1.0))
    updated = await svc.update_item(item.id, UpdateItemRequest(name="renamed", status="archived", price=2.5))
    assert updated.name == "renamed"
    assert str(updated.status) == "archived"
    assert updated.price == pytest.approx(2.5)
    assert updated.description == item.description
    assert any(e.subject == "item.updated" for e in repo.outbox)


async def test_delete_item_publishes_event(svc: ItemService, repo: FakeItemRepository) -> None:
    item = await svc.create_item(CreateItemRequest(name="widget", price=1.0))
    await svc.delete_item(item.id)
    assert any(e.subject == "item.deleted" for e in repo.outbox)
    with pytest.raises(apperror.AppError):
        await svc.get_item(item.id)


async def test_list_items_clamps_limit(svc: ItemService) -> None:
    for i in range(3):
        await svc.create_item(CreateItemRequest(name=f"item-{i}", price=1.0))
    items, total = await svc.list_items(offset=0, limit=500, status="")
    assert total == 3
    assert len(items) == 3
