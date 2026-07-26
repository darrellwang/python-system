"""Unit tests for ItemService with in-memory fakes (no DB / NATS needed).

Mirrors golang-app/internal/service/item_service_test.go.
"""

import asyncio

import pytest

from python_app.domain import CreateItemRequest, Item, UpdateItemRequest
from python_app.service import ItemService
from python_commons import apperror


class FakeItemRepository:
    def __init__(self) -> None:
        self.items: dict[str, Item] = {}

    async def create(self, item: Item) -> None:
        self.items[item.id] = item

    async def get_by_id(self, item_id: str) -> Item:
        if item_id not in self.items:
            raise LookupError(f"item {item_id}: not found")
        return self.items[item_id]

    async def list(self, offset: int, limit: int, status: str) -> tuple[list[Item], int]:
        filtered = [i for i in self.items.values() if not status or str(i.status) == status]
        return filtered[offset : offset + limit], len(filtered)

    async def update(self, item: Item) -> None:
        self.items[item.id] = item

    async def delete(self, item_id: str) -> None:
        self.items.pop(item_id, None)


class FakePublisher:
    def __init__(self) -> None:
        self.created: list[Item] = []
        self.updated: list[Item] = []
        self.deleted: list[str] = []

    async def publish_item_created(self, item: Item) -> None:
        self.created.append(item)

    async def publish_item_updated(self, item: Item) -> None:
        self.updated.append(item)

    async def publish_item_deleted(self, item_id: str) -> None:
        self.deleted.append(item_id)


async def _drain_tasks() -> None:
    """Let fire-and-forget publish tasks run."""
    await asyncio.sleep(0)
    await asyncio.sleep(0)


@pytest.fixture
def repo() -> FakeItemRepository:
    return FakeItemRepository()


@pytest.fixture
def publisher() -> FakePublisher:
    return FakePublisher()


@pytest.fixture
def svc(repo: FakeItemRepository, publisher: FakePublisher) -> ItemService:
    return ItemService(repo, publisher)


async def test_create_item_success(svc: ItemService, publisher: FakePublisher) -> None:
    item = await svc.create_item(CreateItemRequest(name="widget", description="d", tags=["t1"]))
    assert item.id
    assert str(item.status) == "active"
    await _drain_tasks()
    assert len(publisher.created) == 1


async def test_create_item_requires_name(svc: ItemService) -> None:
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.create_item(CreateItemRequest(name=""))
    assert exc_info.value.status_code == 400


async def test_get_item_not_found(svc: ItemService) -> None:
    with pytest.raises(apperror.AppError) as exc_info:
        await svc.get_item("missing")
    assert exc_info.value.status_code == 404


async def test_update_item_partial(svc: ItemService, publisher: FakePublisher) -> None:
    item = await svc.create_item(CreateItemRequest(name="widget"))
    updated = await svc.update_item(item.id, UpdateItemRequest(name="renamed", status="archived"))
    assert updated.name == "renamed"
    assert str(updated.status) == "archived"
    assert updated.description == item.description
    await _drain_tasks()
    assert len(publisher.updated) == 1


async def test_delete_item_publishes_event(svc: ItemService, publisher: FakePublisher) -> None:
    item = await svc.create_item(CreateItemRequest(name="widget"))
    await svc.delete_item(item.id)
    await _drain_tasks()
    assert publisher.deleted == [item.id]
    with pytest.raises(apperror.AppError):
        await svc.get_item(item.id)


async def test_list_items_clamps_limit(svc: ItemService) -> None:
    for i in range(3):
        await svc.create_item(CreateItemRequest(name=f"item-{i}"))
    items, total = await svc.list_items(offset=0, limit=500, status="")
    assert total == 3
    assert len(items) == 3
