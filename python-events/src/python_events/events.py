"""Event contracts shared between services.

Mirrors golang-events: NATS subject constants, a generic event envelope,
and typed payloads for every domain event.
"""

from datetime import UTC, datetime

from pydantic import BaseModel, Field

# ============================================================
# NATS Subject constants
# ============================================================


class Subjects:
    """NATS subject constants."""

    # Item events
    ITEM_CREATED = "item.created"
    ITEM_UPDATED = "item.updated"
    ITEM_DELETED = "item.deleted"
    ITEM_EXTERNAL_CREATE = "item.external.create"

    # Item request-reply
    ITEM_GET_BY_ID = "item.get_by_id"

    # Order events
    ORDER_CREATED = "order.created"
    ORDER_UPDATED = "order.updated"
    ORDER_CANCELED = "order.canceled"


# ============================================================
# Generic event envelope
# ============================================================


class Event[T](BaseModel):
    """Generic envelope for all domain events."""

    id: str
    type: str
    source: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    data: T


# ============================================================
# Item event payloads
# ============================================================


class ItemCreatedData(BaseModel):
    """Payload for item.created."""

    id: str
    name: str
    description: str
    status: str
    price: float
    tags: list[str] = []


class ItemUpdatedData(BaseModel):
    """Payload for item.updated."""

    id: str
    name: str
    description: str
    status: str
    price: float
    tags: list[str] = []


class ItemDeletedData(BaseModel):
    """Payload for item.deleted."""

    id: str


# ============================================================
# Order event payloads
# ============================================================


class OrderItem(BaseModel):
    """One line item in an order event payload."""

    item_id: str
    item_name: str
    price: float
    quantity: int


class OrderCreatedData(BaseModel):
    """Payload for order.created."""

    id: str
    items: list[OrderItem]
    total: float
    status: str


class OrderUpdatedData(BaseModel):
    """Payload for order.updated."""

    id: str
    items: list[OrderItem]
    total: float
    status: str


class OrderCanceledData(BaseModel):
    """Payload for order.canceled."""

    id: str
    reason: str


# ============================================================
# Item request-reply payloads
# ============================================================


class GetItemRequest(BaseModel):
    """Request body for item.get_by_id."""

    id: str


class GetItemResponse(BaseModel):
    """Response body for item.get_by_id."""

    id: str
    name: str
    description: str
    status: str
    price: float
    tags: list[str] = []
