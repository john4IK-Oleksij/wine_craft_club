from __future__ import annotations

from typing import Any

from django.http import HttpRequest

from .models import Cart


def get_cart_from_request(request: HttpRequest) -> Cart | None:
    """Отримання або пошук поточного кошика для користувача чи сесії"""
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
        if not cart and request.session.session_key:
            cart = Cart.objects.filter(session_key=request.session.session_key).first()
            if cart:
                cart.user = request.user
                cart.save()
        return cart

    if request.session.session_key:
        return Cart.objects.filter(session_key=request.session.session_key).first()

    return None


def cart_context(request: HttpRequest) -> dict[str, Any]:
    """Глобальний контекст-процесор кошика для бейджа у навігаційній панелі"""
    cart = get_cart_from_request(request)
    if not cart:
        return {
            "cart_items_count": 0,
            "cart_total_price": 0,
            "cart_wine_ids": set(),
        }

    return {
        "cart_items_count": cart.total_quantity,
        "cart_total_price": cart.total_price,
        "cart_wine_ids": set(cart.items.values_list("wine_id", flat=True)),
    }
