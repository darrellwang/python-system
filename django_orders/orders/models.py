"""Order management data models."""
from django.db import models


class Product(models.Model):
    """A product that can be ordered."""

    name = models.CharField(max_length=200, verbose_name="商品名称")
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="单价")
    stock = models.PositiveIntegerField(default=0, verbose_name="库存")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        verbose_name = "商品"
        verbose_name_plural = "商品"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.name


class Order(models.Model):
    """A customer order."""

    STATUS_CHOICES = [
        ("pending", "待支付"),
        ("paid", "已支付"),
        ("shipped", "已发货"),
        ("completed", "已完成"),
        ("cancelled", "已取消"),
    ]

    customer_name = models.CharField(max_length=100, verbose_name="客户姓名")
    customer_email = models.EmailField(verbose_name="客户邮箱")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="pending", verbose_name="状态"
    )
    total_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="总金额"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        verbose_name = "订单"
        verbose_name_plural = "订单"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Order #{self.id} - {self.customer_name}"


class OrderItem(models.Model):
    """A line item within an order."""

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="items", verbose_name="订单"
    )
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="order_items", verbose_name="商品"
    )
    quantity = models.PositiveIntegerField(default=1, verbose_name="数量")
    unit_price = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name="单价(下单时)"
    )

    class Meta:
        verbose_name = "订单项"
        verbose_name_plural = "订单项"

    @property
    def subtotal(self) -> float:
        return float(self.unit_price) * self.quantity

    def __str__(self) -> str:
        return f"{self.product.name} x{self.quantity}"
