from __future__ import annotations

from django.urls import path

from .views import (
    AddToCartView,
    CartDetailView,
    CheckoutView,
    OrderDetailView,
    OrderListView,
    OrderPassportPDFView,
    RemoveCartItemView,
    UpdateCartItemView,
)

urlpatterns = [
    path("cart/", CartDetailView.as_view(), name="cart"),
    path("cart/add/<int:wine_id>/", AddToCartView.as_view(), name="cart-add"),
    path("cart/update/<int:item_id>/", UpdateCartItemView.as_view(), name="cart-update"),
    path("cart/remove/<int:item_id>/", RemoveCartItemView.as_view(), name="cart-remove"),
    path("checkout/", CheckoutView.as_view(), name="checkout"),
    path("orders/", OrderListView.as_view(), name="order-list"),
    path("orders/<uuid:public_id>/", OrderDetailView.as_view(), name="order-detail"),
    path(
        "orders/<uuid:public_id>/passport/",
        OrderPassportPDFView.as_view(),
        name="order-passport-pdf",
    ),
]
