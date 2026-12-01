"""
REST API Views for Cart and Orders (Iteration 9).
"""

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import F, QuerySet
from rest_framework import status, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from config.permissions import IsOwnerOrStaff
from wines.models import Wine

from .models import Cart, CartItem, Order, OrderItem
from .serializers import (
    AddCartItemSerializer,
    CartSerializer,
    CreateOrderSerializer,
    OrderSerializer,
)


class CartAPIView(APIView):
    """
    REST API для винного кошика клієнта:
    - GET /api/v1/cart/ — перегляд кошика та розрахунок вартості
    - POST /api/v1/cart/ — додавання або зміна кількості пляшок {"wine_id": 1, "quantity": 2}
    - DELETE /api/v1/cart/ — видалення пляшки {"wine_id": 1} або очищення всього кошика
    """

    permission_classes = [IsAuthenticated]

    def _get_user_cart(self, user: Any) -> Cart:
        cart, _ = Cart.objects.get_or_create(user=user)
        return cart

    def get(self, request: Request) -> Response:
        cart = self._get_user_cart(request.user)
        serializer = CartSerializer(cart)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request: Request) -> Response:
        serializer = AddCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        wine_id: int = serializer.validated_data["wine_id"]
        quantity: int = serializer.validated_data.get("quantity", 1)

        try:
            wine = Wine.objects.select_related("sommelier", "sommelier__profile").get(
                pk=wine_id, is_active=True
            )
        except Wine.DoesNotExist:
            raise ValidationError({"wine_id": "Вино не знайдено або знято з продажу."}) from None

        # Заборона покупки власного вина
        if wine.sommelier_id == request.user.pk:
            raise ValidationError(
                {"wine": "Ви не можете додавати власні вина до кошика."}
            )

        # Перевірка доступності вина
        somm = getattr(wine, "sommelier", None)
        profile = getattr(somm, "profile", None)
        if profile and profile.is_suspended:
            raise ValidationError(
                {"wine": "Авторське вино тимчасово недоступне для замовлення."}
            )

        if wine.stock < quantity:
            raise ValidationError(
                {"stock": f"Доступно лише {wine.stock} пляшок цього вінтажу."}
            )

        cart = self._get_user_cart(request.user)
        item, created = CartItem.objects.get_or_create(cart=cart, wine=wine)
        if created:
            item.quantity = quantity
        else:
            item.quantity = quantity
        item.save()

        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    def delete(self, request: Request) -> Response:
        cart = self._get_user_cart(request.user)
        wine_id = request.data.get("wine_id") or request.query_params.get("wine_id")
        item_id = request.data.get("item_id") or request.query_params.get("item_id")

        if wine_id:
            cart.items.filter(wine_id=wine_id).delete()
        elif item_id:
            cart.items.filter(id=item_id).delete()
        else:
            cart.items.all().delete()

        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)


class OrderViewSet(viewsets.ModelViewSet[Order]):
    """
    REST API ViewSet для замовлень маркетплейсу:
    - GET /api/v1/orders/ — історія замовлень (BOLA: покупець бачить лише власні замовлення)
    - GET /api/v1/orders/{public_id}/ — деталі замовлення
    - POST /api/v1/orders/ — оформлення замовлення на базі поточного кошика
    - PATCH /api/v1/orders/{public_id}/ — зміна статусу/ТТН (виключно адміністратор або staff)
    """

    lookup_field = "public_id"
    permission_classes = [IsAuthenticated, IsOwnerOrStaff]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_serializer_class(self) -> type[Any]:
        if self.action == "create":
            return CreateOrderSerializer
        return OrderSerializer

    def get_queryset(self) -> QuerySet[Order]:
        user = self.request.user
        base_qs = Order.objects.select_related("user").prefetch_related("items")

        if user.is_staff or user.is_superuser:
            return base_qs.all()

        # Суворий захист від BOLA/IDOR — тільки власні замовлення користувача
        return base_qs.filter(user=user)

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = CreateOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = request.user
        try:
            cart = Cart.objects.get(user=user)
        except Cart.DoesNotExist:
            raise ValidationError({"cart": "Ваш кошик порожній."}) from None

        if not cart.items.exists():
            raise ValidationError({"cart": "Ваш кошик порожній."})

        if not cart.is_checkout_ready:
            raise ValidationError(
                {"cart": "Кошик містить недоступні товари або пляшки заморожених сомельє."}
            )

        with transaction.atomic():
            cart_items = [
                item
                for item in cart.items.select_related(
                    "wine", "wine__sommelier", "wine__sommelier__profile"
                ).order_by("added_at", "pk")
                if item.is_available
            ]
            purchased_pks = [item.pk for item in cart_items]
            wine_ids = [item.wine_id for item in cart_items]
            locked_wines = {
                w.pk: w for w in Wine.objects.select_for_update().filter(pk__in=wine_ids)
            }

            order = Order.objects.create(
                user=user,
                buyer_name=data["buyer_name"],
                buyer_email=data["buyer_email"],
                buyer_phone=data["buyer_phone"],
                delivery_method=data["delivery_method"],
                city=data["city"],
                destination=data["destination"],
                notes=data.get("notes", ""),
                total_price=Decimal("0.00"),
            )

            computed_total = Decimal("0.00")
            for item in cart_items:
                locked_wine = locked_wines.get(item.wine_id)
                if not locked_wine or locked_wine.stock < item.quantity:
                    raise ValidationError({
                        "stock": f"На складі недостатньо залишку для «{item.wine.title}»."
                    })

                line_subtotal = locked_wine.price * item.quantity
                computed_total += line_subtotal

                OrderItem.objects.create(
                    order=order,
                    wine=locked_wine,
                    wine_title=locked_wine.title,
                    winery_name=locked_wine.winery,
                    unit_price=locked_wine.price,
                    quantity=item.quantity,
                    subtotal=line_subtotal,
                )

                # Атомарне списання зі складу
                Wine.objects.filter(pk=locked_wine.pk).update(
                    stock=F("stock") - item.quantity
                )

            order.total_price = computed_total
            order.save(update_fields=["total_price"])

            # Очищення замовлених доступних позицій з кошика
            cart.items.filter(pk__in=purchased_pks).delete()

        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        if not (request.user.is_staff or request.user.is_superuser):
            raise PermissionDenied(
                "Тільки адміністратор або персонал маркетплейсу має право змінювати статус або ТТН."
            )
        return super().partial_update(request, *args, **kwargs)
