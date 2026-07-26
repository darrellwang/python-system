"""HTTP handlers and routes for the item service.

Mirrors golang-app/internal/ports/http/event/handler.go:

    GET    /rest/v1/items
    POST   /rest/v1/items
    GET    /rest/v1/items/{id}
    PATCH  /rest/v1/items/{id}
    DELETE /rest/v1/items/{id}
"""

from fastapi import APIRouter
from starlette.responses import Response

from python_app.domain import CreateItemRequest, Page, UpdateItemRequest
from python_app.service import ItemService
from python_commons import httputil


class ItemHandler:
    """HTTP entry-point adapter for items."""

    def __init__(self, svc: ItemService) -> None:
        self._svc = svc
        self.router = APIRouter(prefix="/rest/v1/items", tags=["items"])
        self.router.add_api_route("", self.list_items, methods=["GET"])
        self.router.add_api_route("", self.create_item, methods=["POST"])
        self.router.add_api_route("/{item_id}", self.get_item, methods=["GET"])
        self.router.add_api_route("/{item_id}", self.update_item, methods=["PATCH"])
        self.router.add_api_route("/{item_id}", self.delete_item, methods=["DELETE"])

    async def create_item(self, req: CreateItemRequest) -> Response:
        item = await self._svc.create_item(req)
        return httputil.created(item.model_dump(mode="json"))

    async def get_item(self, item_id: str) -> Response:
        item = await self._svc.get_item(item_id)
        return httputil.ok(item.model_dump(mode="json"))

    async def list_items(self, offset: int = 0, limit: int = 20, status: str = "") -> Response:
        items, total = await self._svc.list_items(offset, limit, status)
        page = Page(
            items=[item.model_dump(mode="json") for item in items],
            total=total,
            offset=offset,
            limit=limit,
        )
        return httputil.ok(page.model_dump(mode="json"))

    async def update_item(self, item_id: str, req: UpdateItemRequest) -> Response:
        item = await self._svc.update_item(item_id, req)
        return httputil.ok(item.model_dump(mode="json"))

    async def delete_item(self, item_id: str) -> Response:
        await self._svc.delete_item(item_id)
        return httputil.no_content()
