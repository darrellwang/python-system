"""HTTP handlers and routes for the order service.

Mirrors golang-app2/internal/ports/http/event/handler.go:

    GET    /rest/v1/orders
    POST   /rest/v1/orders
    GET    /rest/v1/orders/{id}
    PATCH  /rest/v1/orders/{id}
    DELETE /rest/v1/orders/{id}   (cancel)
"""

from fastapi import APIRouter
from starlette.responses import Response

from python_app2.domain import CreateOrderRequest, Page, UpdateOrderRequest
from python_app2.service import OrderService
from python_commons import httputil


class OrderHandler:
    """HTTP entry-point adapter for orders."""

    def __init__(self, svc: OrderService) -> None:
        self._svc = svc
        self.router = APIRouter(prefix="/rest/v1/orders", tags=["orders"])
        self.router.add_api_route("", self.list_orders, methods=["GET"])
        self.router.add_api_route("", self.create_order, methods=["POST"])
        self.router.add_api_route("/{order_id}", self.get_order, methods=["GET"])
        self.router.add_api_route("/{order_id}", self.update_order, methods=["PATCH"])
        self.router.add_api_route("/{order_id}", self.cancel_order, methods=["DELETE"])

    async def create_order(self, req: CreateOrderRequest) -> Response:
        order = await self._svc.create_order(req)
        return httputil.created(order.model_dump(mode="json"))

    async def get_order(self, order_id: str) -> Response:
        order = await self._svc.get_order(order_id)
        return httputil.ok(order.model_dump(mode="json"))

    async def list_orders(self, offset: int = 0, limit: int = 20, status: str = "") -> Response:
        orders, total = await self._svc.list_orders(offset, limit, status)
        page = Page(
            items=[order.model_dump(mode="json") for order in orders],
            total=total,
            offset=offset,
            limit=limit,
        )
        return httputil.ok(page.model_dump(mode="json"))

    async def update_order(self, order_id: str, req: UpdateOrderRequest) -> Response:
        order = await self._svc.update_order(order_id, req)
        return httputil.ok(order.model_dump(mode="json"))

    async def cancel_order(self, order_id: str) -> Response:
        await self._svc.cancel_order(order_id)
        return httputil.no_content()
