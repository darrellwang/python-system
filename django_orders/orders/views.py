"""API views for the orders app."""
from rest_framework import viewsets

from .models import Order, Product
from .serializers import OrderSerializer, ProductSerializer


class ProductViewSet(viewsets.ModelViewSet):
    """CRUD for products."""

    queryset = Product.objects.all()
    serializer_class = ProductSerializer


class OrderViewSet(viewsets.ModelViewSet):
    """CRUD for orders, including nested line items."""

    queryset = Order.objects.prefetch_related("items__product").all()
    serializer_class = OrderSerializer
