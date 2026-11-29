from __future__ import annotations

from typing import cast

from django.contrib.auth.models import User
from django.http import HttpRequest

from .models import Cart


def get_or_create_cart(request: HttpRequest) -> Cart:
    """Отримує існуючий або створює новий кошик для користувача чи анонімної сесії"""
    if request.user.is_authenticated:
        user = cast(User, request.user)
        cart = Cart.objects.filter(user=user).first()
        if not cart:
            if request.session.session_key:
                cart = Cart.objects.filter(session_key=request.session.session_key).first()
                if cart:
                    cart.user = user
                    cart.save()
                    return cart
            cart = Cart.objects.create(user=user)
        return cart

    if not request.session.session_key:
        request.session.save()

    session_key = str(request.session.session_key)
    cart, _ = Cart.objects.get_or_create(session_key=session_key)
    return cart
