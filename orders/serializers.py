"""
DRF Serializers for Cart and Orders (Iteration 9).
"""

from typing import Any

from rest_framework import serializers

from .models import Cart, CartItem, DeliveryMethod, Order, OrderItem


class CartItemSerializer(serializers.ModelSerializer[CartItem]):
    """Серіалізатор елемента кошика для REST API"""

    wine_id = serializers.ReadOnlyField(source="wine.id")
    wine_public_id = serializers.ReadOnlyField(source="wine.public_id")
    wine_slug = serializers.ReadOnlyField(source="wine.slug")
    wine_title = serializers.ReadOnlyField(source="wine.title")
    winery_name = serializers.ReadOnlyField(source="wine.winery")
    unit_price = serializers.ReadOnlyField(source="wine.price")
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    is_available = serializers.BooleanField(read_only=True)
    is_sommelier_suspended = serializers.BooleanField(read_only=True)
    is_out_of_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = CartItem
        fields = (
            "id",
            "wine_id",
            "wine_public_id",
            "wine_slug",
            "wine_title",
            "winery_name",
            "unit_price",
            "quantity",
            "subtotal",
            "is_available",
            "is_sommelier_suspended",
            "is_out_of_stock",
            "added_at",
        )
        read_only_fields = (
            "id",
            "wine_id",
            "wine_public_id",
            "wine_slug",
            "wine_title",
            "winery_name",
            "unit_price",
            "subtotal",
            "is_available",
            "is_sommelier_suspended",
            "is_out_of_stock",
            "added_at",
        )


class CartSerializer(serializers.ModelSerializer[Cart]):
    """Серіалізатор винного кошика із вкладеними позиціями"""

    items = CartItemSerializer(many=True, read_only=True)
    total_quantity = serializers.IntegerField(read_only=True)
    total_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    has_suspended_items = serializers.BooleanField(read_only=True)
    has_out_of_stock_items = serializers.BooleanField(read_only=True)
    is_checkout_ready = serializers.BooleanField(read_only=True)

    class Meta:
        model = Cart
        fields = (
            "id",
            "total_quantity",
            "total_price",
            "has_suspended_items",
            "has_out_of_stock_items",
            "is_checkout_ready",
            "items",
            "updated_at",
        )
        read_only_fields = fields


class AddCartItemSerializer(serializers.Serializer[Any]):
    """Серіалізатор для додавання пляшки до кошика або зміни кількості"""

    wine_id = serializers.IntegerField(required=True)
    quantity = serializers.IntegerField(required=False, default=1, min_value=1)


class OrderItemSerializer(serializers.ModelSerializer[OrderItem]):
    """Серіалізатор купленої пляшки у замовленні"""

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "wine_title",
            "winery_name",
            "unit_price",
            "quantity",
            "subtotal",
        )
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer[Order]):
    """Серіалізатор замовлення для перегляду клієнтом або адміністратором"""

    items = OrderItemSerializer(many=True, read_only=True)
    public_id = serializers.UUIDField(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    delivery_method_display = serializers.CharField(
        source="get_delivery_method_display", read_only=True
    )

    class Meta:
        model = Order
        fields = (
            "public_id",
            "status",
            "status_display",
            "delivery_method",
            "delivery_method_display",
            "city",
            "destination",
            "tracking_number",
            "buyer_name",
            "buyer_email",
            "buyer_phone",
            "notes",
            "total_price",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "public_id",
            "status_display",
            "delivery_method_display",
            "total_price",
            "items",
            "created_at",
            "updated_at",
        )


class CreateOrderSerializer(serializers.Serializer[Any]):
    """Серіалізатор оформлення замовлення на базі кошика покупця"""

    delivery_method = serializers.ChoiceField(choices=DeliveryMethod.choices)
    city = serializers.CharField(max_length=100)
    destination = serializers.CharField(max_length=255)
    buyer_name = serializers.CharField(max_length=150)
    buyer_email = serializers.EmailField()
    buyer_phone = serializers.CharField(max_length=20)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
