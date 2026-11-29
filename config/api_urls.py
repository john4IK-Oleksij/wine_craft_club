"""
Central API URL routing for Wine Vault (Iteration 9: REST API & SimpleJWT).
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from orders.api_views import CartAPIView, OrderViewSet
from wines.api_views import WineStoryViewSet, WineViewSet

router = DefaultRouter()
router.register(r"wines", WineViewSet, basename="api-wines")
router.register(r"stories", WineStoryViewSet, basename="api-stories")
router.register(r"orders", OrderViewSet, basename="api-orders")

urlpatterns = [
    # JWT Автентифікація (отримання та оновлення токенів)
    path("token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    # Кошик
    path("cart/", CartAPIView.as_view(), name="api-cart"),
    # ViewSets (wines, stories, orders)
    path("", include(router.urls)),
]
