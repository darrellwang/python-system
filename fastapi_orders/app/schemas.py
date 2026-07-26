"""Pydantic schemas for request/response validation."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Product ----------
class ProductCreate(BaseModel):
    name: str = Field(max_length=200)
    price: float = Field(gt=0)
    stock: int = Field(default=0, ge=0)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    price: float | None = Field(default=None, gt=0)
    stock: int | None = Field(default=None, ge=0)


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price: float
    stock: int
    created_at: datetime


# ---------- Order ----------
class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(default=1, gt=0)


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str = ""
    quantity: int
    unit_price: float
    subtotal: float = 0


class OrderCreate(BaseModel):
    customer_name: str = Field(max_length=100)
    customer_email: EmailStr
    status: str = "pending"
    items: list[OrderItemCreate] = Field(default_factory=list)


class OrderUpdate(BaseModel):
    status: str | None = None


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str
    customer_email: str
    status: str
    total_amount: float
    created_at: datetime
    items: list[OrderItemOut] = []
