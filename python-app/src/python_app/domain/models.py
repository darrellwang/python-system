"""Item entity, DTOs, and pagination.

Mirrors golang-app/internal/domain/models.go.
"""

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel


class ItemStatus(StrEnum):
    """Lifecycle status of an item."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


class Item(BaseModel):
    """Aggregate root."""

    id: str
    name: str
    description: str
    status: ItemStatus
    price: float
    tags: list[str] = []
    created_at: datetime
    updated_at: datetime


class CreateItemRequest(BaseModel):
    """DTO for creating an item."""

    name: str
    description: str = ""
    price: float
    tags: list[str] = []


class UpdateItemRequest(BaseModel):
    """DTO for partial item updates (only set fields are applied)."""

    name: str | None = None
    description: str | None = None
    status: ItemStatus | None = None
    price: float | None = None
    tags: list[str] | None = None


class ItemView(BaseModel):
    """Projection returned by cross-service lookups."""

    id: str
    name: str
    description: str
    status: ItemStatus
    price: float
    tags: list[str] = []


class Page(BaseModel):
    """Paginated list and total."""

    items: list[Any]
    total: int
    offset: int
    limit: int
