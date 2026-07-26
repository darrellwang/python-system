"""Admin registration for the orders app."""
from django.contrib import admin

from .models import Order, OrderItem, Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "price", "stock", "created_at"]
    search_fields = ["name"]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ["subtotal"]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["id", "customer_name", "status", "total_amount", "created_at"]
    list_filter = ["status"]
    search_fields = ["customer_name", "customer_email"]
    inlines = [OrderItemInline]


admin.site.register(OrderItem)
