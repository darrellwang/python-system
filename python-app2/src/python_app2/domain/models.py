"""Order entity, DTOs, and pagination.

Mirrors golang-app2/internal/domain/models.go.
"""

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel


class OrderStatus(StrEnum):
    """Lifecycle state of an order."""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELED = "canceled"


class OrderItem(BaseModel):
    """One line item in an order."""

    id: str
    item_id: str
    item_name: str
    price: float
    quantity: int


class Order(BaseModel):
    """Aggregate root."""

    id: str
    status: OrderStatus
    total: float
    note: str
    items: list[OrderItem] = []
    created_at: datetime
    updated_at: datetime


class CreateOrderItemReq(BaseModel):
    """DTO for one line item at creation.

    Price is taken from the Item service catalog, not the client.
    """

    item_id: str
    quantity: int


class CreateOrderRequest(BaseModel):
    """DTO for creating an order."""

    note: str = ""
    items: list[CreateOrderItemReq]


class UpdateOrderRequest(BaseModel):
    """DTO for partial order updates."""

    status: OrderStatus | None = None
    note: str | None = None


class ItemView(BaseModel):
    """Projection of an item used by the order service."""

    id: str
    name: str
    description: str
    status: str
    price: float
    tags: list[str] = []


class Page(BaseModel):
    """Paginated list and total."""

    items: list[Any]
    total: int
    offset: int
    limit: int
