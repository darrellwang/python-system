"""Order API routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import crud, models, schemas
from ..database import get_db

router = APIRouter(prefix="/orders", tags=["orders"])


def _build_order_out(order: models.Order) -> schemas.OrderOut:
    items = [
        schemas.OrderItemOut(
            id=i.id,
            product_id=i.product_id,
            product_name=i.product.name if i.product else "",
            quantity=i.quantity,
            unit_price=i.unit_price,
            subtotal=round(float(i.unit_price) * i.quantity, 2),
        )
        for i in order.items
    ]
    return schemas.OrderOut(
        id=order.id,
        customer_name=order.customer_name,
        customer_email=order.customer_email,
        status=order.status,
        total_amount=order.total_amount,
        created_at=order.created_at,
        items=items,
    )


@router.get("", response_model=list[schemas.OrderOut])
def list_orders(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return [_build_order_out(o) for o in crud.get_orders(db, skip, limit)]


@router.get("/{order_id}", response_model=schemas.OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = crud.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    return _build_order_out(order)


@router.post("", response_model=schemas.OrderOut, status_code=201)
def create_order(data: schemas.OrderCreate, db: Session = Depends(get_db)):
    try:
        order = crud.create_order(db, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _build_order_out(order)


@router.patch("/{order_id}", response_model=schemas.OrderOut)
def update_order(
    order_id: int, data: schemas.OrderUpdate, db: Session = Depends(get_db)
):
    order = crud.update_order(db, order_id, data)
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    return _build_order_out(order)


@router.delete("/{order_id}", status_code=204)
def delete_order(order_id: int, db: Session = Depends(get_db)):
    if not crud.delete_order(db, order_id):
        raise HTTPException(status_code=404, detail="订单不存在")
