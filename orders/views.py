from __future__ import annotations

import logging
import threading
import uuid
from decimal import Decimal
from typing import Any, cast

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F, QuerySet
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import DetailView, ListView

from config.emails import send_vault_email
from wines.models import Wine

from .forms import CheckoutForm
from .models import CartItem, Order, OrderItem
from .pdf import generate_order_passport_pdf
from .services import get_or_create_cart

logger = logging.getLogger(__name__)


class CartDetailView(View):
    """Детальний перегляд кошика з перевіркою Soft Lock сомельє (Ітерація 7.1 та 7.2)"""

    template_name = "orders/cart.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        cart = get_or_create_cart(request)
        items = cart.items.select_related(
            "wine", "wine__sommelier", "wine__sommelier__profile"
        ).order_by("added_at", "pk")

        context: dict[str, Any] = {
            "cart": cart,
            "items": items,
            "has_suspended_items": cart.has_suspended_items,
            "has_out_of_stock_items": cart.has_out_of_stock_items,
            "has_own_wine_items": cart.has_own_wine_items,
            "is_checkout_ready": cart.is_checkout_ready,
        }
        return render(request, self.template_name, context)


class AddToCartView(View):
    """Додавання пляшки вина до кошика"""

    def post(self, request: HttpRequest, wine_id: int) -> HttpResponse:
        wine = get_object_or_404(
            Wine.objects.select_related("sommelier", "sommelier__profile"),
            pk=wine_id,
        )

        # Перевірка ліцензії сомельє та заборона покупки власного лоту
        profile = getattr(wine.sommelier, "profile", None)
        is_ajax = (
            request.headers.get("x-requested-with") == "XMLHttpRequest"
            or request.POST.get("ajax") == "1"
        )
        if request.user.is_authenticated and wine.sommelier_id == request.user.pk:
            msg = "Ви не можете додавати власні вина до кошика — це ваш лот."
            if is_ajax:
                return JsonResponse({"status": "error", "message": msg}, status=400)
            messages.error(request, msg)
            return redirect(wine.get_absolute_url())

        if profile and profile.is_suspended:
            msg = f"Вино «{wine.title}» тимчасово недоступне для замовлення."
            if is_ajax:
                return JsonResponse({"status": "error", "message": msg}, status=400)
            messages.error(request, msg)
            return redirect(wine.get_absolute_url())

        if wine.stock <= 0:
            msg = f"На жаль, вино «{wine.title}» зараз відсутнє на складі."
            if is_ajax:
                return JsonResponse({"status": "error", "message": msg}, status=400)
            messages.error(request, msg)
            return redirect(wine.get_absolute_url())

        raw_qty = request.POST.get("quantity", "1")
        try:
            quantity = max(1, int(raw_qty))
        except ValueError:
            quantity = 1

        if quantity > wine.stock:
            quantity = wine.stock
            messages.warning(
                request,
                f"Кількість обмежено наявним залишком на складі ({wine.stock} пляшок).",
            )

        cart = get_or_create_cart(request)
        item, created = CartItem.objects.get_or_create(cart=cart, wine=wine)

        if not created:
            info_msg = (
                f"«{wine.title}» вже у вашому кошику. Кількість пляшок можна змінити у кошику."
            )
            if is_ajax:
                return JsonResponse({
                    "status": "already_in_cart",
                    "cart_items_count": cart.total_quantity,
                    "message": info_msg,
                })
            messages.info(request, info_msg)
            referer = request.META.get("HTTP_REFERER")
            if referer:
                return redirect(referer)
            return redirect(wine.get_absolute_url())

        item.quantity = quantity
        item.save()

        success_msg = (
            f"«{wine.title}» ({item.quantity} шт.) успішно додано до вашого винного кошика!"
        )
        if is_ajax:
            return JsonResponse({
                "status": "ok",
                "cart_items_count": cart.total_quantity,
                "message": success_msg,
            })

        messages.success(request, success_msg)
        referer = request.META.get("HTTP_REFERER")
        if referer:
            return redirect(referer)
        return redirect(wine.get_absolute_url())


class UpdateCartItemView(View):
    """Оновлення кількості пляшок у позиції кошика"""

    def post(self, request: HttpRequest, item_id: int) -> HttpResponse:
        cart = get_or_create_cart(request)
        item = get_object_or_404(CartItem, pk=item_id, cart=cart)

        raw_qty = request.POST.get("quantity", "1")
        try:
            quantity = int(raw_qty)
        except ValueError:
            quantity = 1

        if quantity <= 0:
            item.delete()
            messages.info(request, f"«{item.wine.title}» видалено з кошика.")
        else:
            if quantity > item.wine.stock:
                item.quantity = item.wine.stock
                messages.warning(
                    request,
                    f"Кількість встановлено на максимум складу ({item.wine.stock} шт.).",
                )
            else:
                item.quantity = quantity
            item.save()

        return redirect("cart")


class RemoveCartItemView(View):
    """Видалення позиції з винного кошика"""

    def post(self, request: HttpRequest, item_id: int) -> HttpResponse:
        cart = get_or_create_cart(request)
        item = get_object_or_404(CartItem, pk=item_id, cart=cart)
        wine_title = item.wine.title
        item.delete()
        messages.info(request, f"«{wine_title}» успішно видалено з вашого кошика.")
        return redirect("cart")


class CheckoutView(LoginRequiredMixin, View):
    """
    Оформлення замовлення (Checkout) з атомарним списанням складу F('stock') - quantity
    та відправкою листа-підтвердження (Ітерація 7.3 та 7.4)
    """

    login_url = reverse_lazy("signup")
    template_name = "orders/checkout.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        cart = get_or_create_cart(request)
        if not cart.items.exists():
            messages.warning(request, "Ваш кошик порожній. Оберіть вино на вітрині.")
            return redirect("index")

        if not cart.is_checkout_ready:
            messages.error(
                request,
                "У вашому кошику є недоступні пляшки або перевищено залишок на складі. "
                "Будь ласка, оновіть кошик перед оформленням.",
            )
            return redirect("cart")

        initial_data: dict[str, Any] = {}
        if request.user.is_authenticated and isinstance(request.user, User):
            user: User = request.user
            profile = getattr(user, "profile", None)
            full_name = f"{user.first_name} {user.last_name}".strip()
            initial_data = {
                "buyer_name": full_name or user.username,
                "buyer_email": user.email,
                "buyer_phone": getattr(profile, "phone", "") if profile else "",
            }

        form = CheckoutForm(initial=initial_data)
        available_items = [
            item
            for item in cart.items.select_related(
                "wine", "wine__sommelier", "wine__sommelier__profile"
            )
            if item.is_available
        ]
        context: dict[str, Any] = {
            "form": form,
            "cart": cart,
            "items": available_items,
        }
        return render(request, self.template_name, context)

    def post(self, request: HttpRequest) -> HttpResponse:
        cart = get_or_create_cart(request)
        if not cart.is_checkout_ready:
            messages.error(request, "Неможливо оформити замовлення: перевірте наявність у кошику.")
            return redirect("cart")

        form = CheckoutForm(request.POST)
        if not form.is_valid():
            available_items = [
                item
                for item in cart.items.select_related(
                    "wine", "wine__sommelier", "wine__sommelier__profile"
                )
                if item.is_available
            ]
            context: dict[str, Any] = {
                "form": form,
                "cart": cart,
                "items": available_items,
            }
            return render(request, self.template_name, context)

        # Атомарна транзакція захисту складу від перепродажу (Concurrency Lock)
        try:
            with transaction.atomic():
                cart_items = [
                    item
                    for item in cart.items.select_related(
                        "wine", "wine__sommelier", "wine__sommelier__profile"
                    ).order_by("added_at", "pk")
                    if item.is_available
                ]
                if not cart_items:
                    raise ValueError("У вашому кошику немає доступних пляшок для оформлення!")

                purchased_item_pks: list[int] = [item.pk for item in cart_items]
                wine_ids: list[int] = [item.wine.pk for item in cart_items]

                # Блокуємо записи у базі даних (SELECT FOR UPDATE) до розрахунку фінальної суми
                locked_wines = {
                    w.pk: w
                    for w in Wine.objects.select_for_update().filter(pk__in=wine_ids)
                }

                order = cast(Order, form.save(commit=False))
                if request.user.is_authenticated and isinstance(request.user, User):
                    order.user = request.user
                order.total_price = Decimal("0.00")
                order.save()

                computed_total = Decimal("0.00")
                for item in cart_items:
                    locked_wine = locked_wines.get(item.wine.pk)
                    if not locked_wine or locked_wine.stock < item.quantity:
                        raise ValueError(
                            f"На жаль, залишку для «{item.wine.title}» недостатньо на складі!"
                        )

                    line_subtotal = locked_wine.price * item.quantity
                    computed_total += line_subtotal

                    # Створення фіксованого знімка позиції замовлення за заблокованою ціною
                    OrderItem.objects.create(
                        order=order,
                        wine=locked_wine,
                        wine_title=locked_wine.title,
                        winery_name=locked_wine.winery,
                        unit_price=locked_wine.price,
                        quantity=item.quantity,
                        subtotal=line_subtotal,
                    )

                    # Атомарне списання залишків на складі
                    Wine.objects.filter(pk=locked_wine.pk).update(
                        stock=F("stock") - item.quantity
                    )

                order.total_price = computed_total
                order.save(update_fields=["total_price"])

                # Очищення замовлених доступних позицій з кошика
                cart.items.filter(pk__in=purchased_item_pks).delete()

        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect("cart")

        # Відправка листа-підтвердження через Gmail SMTP з прикріпленим PDF-паспортом
        def _send_receipt() -> None:
            attachments: list[tuple[str, bytes, str]] = []
            try:
                pdf_bytes = generate_order_passport_pdf(order)
                attachments.append((
                    f"Wine_Passport_Order_{order.pk:05d}.pdf",
                    pdf_bytes,
                    "application/pdf",
                ))
            except Exception as exc:
                logger.error("Помилка генерації PDF для замовлення #%s: %s", order.pk, exc)

            send_vault_email(
                subject=f"Ваше замовлення #{order.pk} успішно прийнято — WINE VAULT",
                recipient_list=[order.buyer_email],
                template_name="emails/order_receipt.html",
                context={
                    "order": order,
                },
                attachments=attachments if attachments else None,
            )

        def _dispatch_receipt() -> None:
            if settings.EMAIL_BACKEND == "django.core.mail.backends.locmem.EmailBackend":
                _send_receipt()
            else:
                threading.Thread(target=_send_receipt, daemon=True).start()

        transaction.on_commit(_dispatch_receipt)

        messages.success(
            request,
            f"Дякуємо! Ваше замовлення #{order.pk} успішно оформлено "
            "та передано сомельє на збирання.",
        )
        return redirect(order.get_absolute_url())


class OrderPassportPDFView(View):
    """
    Генерація та видача PDF «Винного паспорта замовлення» (Ітерація 8.1 та 8.2).
    Захист від BOLA/IDOR: авторизований покупець має доступ лише до власних замовлень.
    """

    def get(self, request: HttpRequest, public_id: uuid.UUID) -> HttpResponse:
        order = get_object_or_404(Order, public_id=public_id)

        # Перевірка прав доступу: власник замовлення, адміністратор або Метр
        is_staff = bool(getattr(request.user, "is_staff", False))
        if order.user and order.user != request.user and not is_staff:
            messages.error(request, "У вас немає прав для завантаження паспорта цього замовлення.")
            return redirect("index")

        pdf_bytes = generate_order_passport_pdf(order)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        filename = f"Wine_Passport_Order_{order.pk:05d}.pdf"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class OrderDetailView(LoginRequiredMixin, DetailView):
    """Детальний перегляд та онлайн-трекінг статусу замовлення (Ітерація 7.5)"""

    model = Order
    template_name = "orders/order_detail.html"
    context_object_name = "order"
    slug_field = "public_id"
    slug_url_kwarg = "public_id"

    def get_queryset(self) -> QuerySet[Order]:
        """Захист IDOR: персонал бачить усі замовлення, покупець — лише свої"""
        is_staff = bool(getattr(self.request.user, "is_staff", False))
        is_super = bool(getattr(self.request.user, "is_superuser", False))
        if is_staff or is_super:
            return Order.objects.all()
        return Order.objects.filter(user=self.request.user)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        order = cast(Order, context["order"])
        context["order_items"] = order.items.select_related("wine")
        return context


class OrderListView(LoginRequiredMixin, ListView):
    """Історія замовлень у кабінеті покупця"""

    model = Order
    template_name = "orders/order_list.html"
    context_object_name = "orders"
    paginate_by = 10

    def get_queryset(self) -> QuerySet[Order]:
        return (
            Order.objects.filter(user=self.request.user)
            .prefetch_related("items")
            .order_by("-created_at")
        )
