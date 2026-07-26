"""API blueprint with resource endpoints."""
from flask import Blueprint, jsonify, request

from .extensions import db
from .models import Order, OrderItem, Product
from .schemas import (
    order_item_input_schema,
    order_list_schema,
    order_schema,
    order_update_schema,
    product_list_schema,
    product_schema,
    product_update_schema,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")


# ---------- Products ----------
@api_bp.get("/products")
def list_products():
    products = Product.query.all()
    return jsonify(product_list_schema.dump(products)), 200


@api_bp.get("/products/<int:product_id>")
def get_product(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        return jsonify({"error": "商品不存在"}), 404
    return jsonify(product_schema.dump(product)), 200


@api_bp.post("/products")
def create_product():
    data = product_schema.load(request.get_json(force=True, silent=True) or {})
    product = Product(**data)
    db.session.add(product)
    db.session.commit()
    return jsonify(product_schema.dump(product)), 201


@api_bp.put("/products/<int:product_id>")
def update_product(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        return jsonify({"error": "商品不存在"}), 404
    data = product_update_schema.load(request.get_json(force=True, silent=True) or {})
    for key, value in data.items():
        setattr(product, key, value)
    db.session.commit()
    return jsonify(product_schema.dump(product)), 200


@api_bp.delete("/products/<int:product_id>")
def delete_product(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        return jsonify({"error": "商品不存在"}), 404
    db.session.delete(product)
    db.session.commit()
    return "", 204


# ---------- Orders ----------
@api_bp.get("/orders")
def list_orders():
    orders = Order.query.all()
    return jsonify(order_list_schema.dump(orders)), 200


@api_bp.get("/orders/<int:order_id>")
def get_order(order_id):
    order = db.session.get(Order, order_id)
    if not order:
        return jsonify({"error": "订单不存在"}), 404
    return jsonify(_dump_order(order)), 200


@api_bp.post("/orders")
def create_order():
    payload = request.get_json(force=True, silent=True) or {}
    data = order_schema.load(payload)
    product_items = data.pop("items")
    order = Order(**data)
    total = 0.0
    for item in product_items:
        product = db.session.get(Product, item["product_id"])
        if not product:
            return jsonify({"error": f"商品不存在: id={item['product_id']}"}), 400
        unit_price = float(product.price)
        order_item = OrderItem(
            product_id=product.id,
            quantity=item["quantity"],
            unit_price=unit_price,
        )
        order.items.append(order_item)
        total += unit_price * item["quantity"]
    order.total_amount = round(total, 2)
    db.session.add(order)
    db.session.commit()
    return jsonify(_dump_order(order)), 201


@api_bp.patch("/orders/<int:order_id>")
def update_order(order_id):
    order = db.session.get(Order, order_id)
    if not order:
        return jsonify({"error": "订单不存在"}), 404
    data = order_update_schema.load(request.get_json(force=True, silent=True) or {})
    order.status = data["status"]
    db.session.commit()
    return jsonify(_dump_order(order)), 200


@api_bp.delete("/orders/<int:order_id>")
def delete_order(order_id):
    order = db.session.get(Order, order_id)
    if not order:
        return jsonify({"error": "订单不存在"}), 404
    db.session.delete(order)
    db.session.commit()
    return "", 204


def _dump_order(order: Order) -> dict:
    """Serialize an order including nested items with computed fields."""
    result = order_schema.dump(order)
    result["items"] = [
        {
            "id": i.id,
            "product_id": i.product_id,
            "product_name": i.product.name if i.product else "",
            "quantity": i.quantity,
            "unit_price": float(i.unit_price),
            "subtotal": i.subtotal,
        }
        for i in order.items.all()
    ]
    return result


# error handling
@api_bp.errorhandler(400)
def bad_request(e):  # pragma: no cover
    return jsonify({"error": "请求数据校验失败", "detail": str(e.description)}), 400
