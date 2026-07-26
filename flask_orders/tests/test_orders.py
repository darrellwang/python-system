"""Unit tests for the Flask order API."""


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json["status"] == "ok"


def test_product_crud(client):
    resp = client.post(
        "/api/products", json={"name": "键盘", "price": 199.0, "stock": 50}
    )
    assert resp.status_code == 201
    pid = resp.json["id"]

    resp = client.get(f"/api/products/{pid}")
    assert resp.status_code == 200
    assert resp.json["name"] == "键盘"

    resp = client.put(f"/api/products/{pid}", json={"price": 179.0})
    assert resp.status_code == 200
    assert resp.json["price"] == 179.0

    resp = client.delete(f"/api/products/{pid}")
    assert resp.status_code == 204


def test_order_flow_computes_total(client):
    resp = client.post(
        "/api/products", json={"name": "鼠标", "price": 99.0, "stock": 30}
    )
    pid = resp.json["id"]

    resp = client.post(
        "/api/orders",
        json={
            "customer_name": "张三",
            "customer_email": "z@example.com",
            "status": "pending",
            "items": [{"product_id": pid, "quantity": 3}],
        },
    )
    assert resp.status_code == 201
    body = resp.json
    assert body["total_amount"] == 297.0
    assert len(body["items"]) == 1
    assert body["items"][0]["subtotal"] == 297.0
    assert body["items"][0]["product_name"] == "鼠标"


def test_order_with_missing_product_returns_400(client):
    resp = client.post(
        "/api/orders",
        json={
            "customer_name": "李四",
            "customer_email": "l@example.com",
            "items": [{"product_id": 9999, "quantity": 1}],
        },
    )
    assert resp.status_code == 400


def test_patch_order_status(client):
    pid = client.post(
        "/api/products", json={"name": "显示器", "price": 899.0, "stock": 10}
    ).json["id"]
    oid = client.post(
        "/api/orders",
        json={
            "customer_name": "王五",
            "customer_email": "w@example.com",
            "items": [{"product_id": pid, "quantity": 1}],
        },
    ).json["id"]

    resp = client.patch(f"/api/orders/{oid}", json={"status": "paid"})
    assert resp.status_code == 200
    assert resp.json["status"] == "paid"


def test_get_missing_order_returns_404(client):
    resp = client.get("/api/orders/9999")
    assert resp.status_code == 404
