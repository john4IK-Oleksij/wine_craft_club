from __future__ import annotations

from django.contrib import admin

from .models import Cart, CartItem, Order, OrderItem


class OrderItemInline(admin.TabularInline):
    """Вбудований список куплених пляшок у панелі замовлення"""

    model = OrderItem
    extra = 0
    readonly_fields = ("wine", "wine_title", "winery_name", "unit_price", "quantity", "subtotal")
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Адміністративна панель керування замовленнями, статусами та ТТН"""

    list_display = (
        "id",
        "buyer_name",
        "status",
        "delivery_method",
        "city",
        "tracking_number",
        "total_price",
        "created_at",
    )
    list_editable = ("status", "tracking_number")
    list_filter = ("status", "delivery_method", "created_at")
    search_fields = (
        "buyer_name",
        "buyer_email",
        "buyer_phone",
        "city",
        "destination",
        "tracking_number",
        "public_id",
    )
    readonly_fields = ("public_id", "total_price", "created_at", "updated_at")
    inlines = (OrderItemInline,)
    fieldsets = (
        (
            "Основна інформація",
            {
                "fields": ("public_id", "user", "status", "total_price"),
            },
        ),
        (
            "Дані покупця",
            {
                "fields": ("buyer_name", "buyer_email", "buyer_phone"),
            },
        ),
        (
            "Доставка та логістика",
            {
                "fields": ("delivery_method", "city", "destination", "tracking_number", "notes"),
            },
        ),
        (
            "Системні мітки",
            {
                "fields": ("created_at", "updated_at"),
            },
        ),
    )


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    readonly_fields = ("wine", "quantity", "added_at")


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    """Адміністративна панель моніторингу активних кошиків"""

    list_display = ("id", "user", "session_key", "total_quantity", "total_price", "updated_at")
    search_fields = ("user__username", "session_key")
    readonly_fields = ("created_at", "updated_at")
    inlines = (CartItemInline,)
