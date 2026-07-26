"""Unit tests for the orders API (run with: python manage.py test)."""
from rest_framework import status
from rest_framework.test import APITestCase

from orders.models import Order, OrderItem, Product


class ProductAPITest(APITestCase):
    def test_create_and_list_product(self):
        resp = self.client.post(
            "/api/products/",
            {"name": "键盘", "price": "199.00", "stock": 50},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Product.objects.count(), 1)

        resp = self.client.get("/api/products/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["count"], 1)

    def test_update_product(self):
        product = Product.objects.create(name="鼠标", price=99, stock=10)
        resp = self.client.put(
            f"/api/products/{product.id}/",
            {"name": "无线鼠标", "price": "129.00", "stock": 8},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        product.refresh_from_db()
        self.assertEqual(product.name, "无线鼠标")


class OrderAPITest(APITestCase):
    def setUp(self):
        self.product = Product.objects.create(name="显示器", price=899, stock=20)

    def test_create_order_computes_total(self):
        resp = self.client.post(
            "/api/orders/",
            {
                "customer_name": "张三",
                "customer_email": "z@example.com",
                "status": "pending",
                "items": [{"product": self.product.id, "quantity": 2}],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(id=resp.data["id"])
        self.assertEqual(order.total_amount, 1798)
        self.assertEqual(order.items.count(), 1)
        # 下单单价应记录为商品当前价格
        item = OrderItem.objects.get(order=order)
        self.assertEqual(item.unit_price, 899)

    def test_order_with_missing_product_returns_400(self):
        resp = self.client.post(
            "/api/orders/",
            {
                "customer_name": "李四",
                "customer_email": "l@example.com",
                "items": [{"product": 9999, "quantity": 1}],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_order_status(self):
        order = Order.objects.create(customer_name="王五", customer_email="w@example.com")
        resp = self.client.patch(
            f"/api/orders/{order.id}/", {"status": "paid"}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, "paid")
