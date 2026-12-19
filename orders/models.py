from __future__ import annotations

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse

from wines.models import Wine

if TYPE_CHECKING:
    from django.db.models.manager import RelatedManager

User = get_user_model()


class DeliveryMethod(models.TextChoices):
    """Способи доставки авторського вина"""

    NOVA_POSHTA_BRANCH = "np_branch", "Нова Пошта (Відділення)"
    NOVA_POSHTA_LOCKER = "np_locker", "Нова Пошта (Поштомат)"
    COURIER = "courier", "Адресна кур'єрська доставка"
    PICKUP = "pickup", "Самовивіз із бутіка Wine Vault"


class OrderStatus(models.TextChoices):
    """Життєвий цикл замовлення"""

    PENDING = "pending", "Нове замовлення"
    PROCESSING = "processing", "Збирається сомельє"
    SHIPPED = "shipped", "Передано в доставку"
    DELIVERED = "delivered", "Доставлено отримувачу"
    CANCELED = "canceled", "Скасовано"


class Cart(models.Model):
    """Кошик покупця (прив'язаний до User або до сесії для гостей)"""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="carts",
        verbose_name="Покупець",
    )
    session_key = models.CharField(
        max_length=40,
        null=True,
        blank=True,
        db_index=True,
        verbose_name="Ключ сесії гостя",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Створено")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Оновлено")

    if TYPE_CHECKING:
        items: RelatedManager[CartItem]

    class Meta:
        verbose_name = "Кошик"
        verbose_name_plural = "Кошики"

    def __str__(self) -> str:
        owner = self.user.username if self.user else f"Гість ({self.session_key})"
        return f"Кошик #{self.pk} ({owner})"

    @property
    def total_quantity(self) -> int:
        """Загальна кількість пляшок у кошику"""
        return sum(item.quantity for item in self.items.all())

    @property
    def available_quantity(self) -> int:
        """Кількість виключно доступних пляшок (без заморожених сомельє)"""
        items = self.items.select_related(
            "wine", "wine__sommelier", "wine__sommelier__profile"
        )
        return sum(item.quantity for item in items if item.is_available)

    @property
    def total_price(self) -> Decimal:
        """Загальна сума виключно доступних пляшок"""
        total = Decimal("0.00")
        items = self.items.select_related(
            "wine", "wine__sommelier", "wine__sommelier__profile"
        )
        for item in items:
            if item.is_available:
                total += item.subtotal
        return total

    @property
    def has_suspended_items(self) -> bool:
        """Чи є у кошику пляшки від сомельє із замороженою ліцензією (Ітерація 7.2)"""
        items = self.items.select_related(
            "wine", "wine__sommelier", "wine__sommelier__profile"
        )
        return any(item.is_sommelier_suspended for item in items)

    @property
    def has_out_of_stock_items(self) -> bool:
        """Чи є у кошику пляшки з перевищенням складських залишків"""
        items = self.items.select_related("wine")
        return any(item.is_out_of_stock for item in items)

    @property
    def has_own_wine_items(self) -> bool:
        """Чи є у кошику власні вина користувача"""
        items = self.items.select_related("wine")
        return any(item.is_own_wine for item in items)

    @property
    def is_checkout_ready(self) -> bool:
        """Чи готовий кошик до переходу на оформлення замовлення (наявність доступних пляшок)"""
        return (
            self.items.exists()
            and self.total_price > Decimal("0.00")
            and self.available_quantity > 0
        )


class CartItem(models.Model):
    """Позиція пляшки вина у кошику"""

    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Кошик",
    )
    wine = models.ForeignKey(
        Wine,
        on_delete=models.CASCADE,
        related_name="cart_items",
        verbose_name="Пляшка вина",
    )
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name="Кількість",
    )
    added_at = models.DateTimeField(auto_now_add=True, verbose_name="Додано")

    class Meta:
        verbose_name = "Позиція кошика"
        verbose_name_plural = "Позиції кошика"
        unique_together = ("cart", "wine")
        ordering = ("added_at", "id")

    def __str__(self) -> str:
        return f"{self.wine.title} x {self.quantity}"

    @property
    def subtotal(self) -> Decimal:
        return self.wine.price * self.quantity

    @property
    def is_sommelier_suspended(self) -> bool:
        """Перевірка чи заморожена ліцензія автора-сомельє (Soft Lock)"""
        somm = getattr(self.wine, "sommelier", None)
        profile = getattr(somm, "profile", None)
        return bool(profile and profile.is_suspended)

    @property
    def is_out_of_stock(self) -> bool:
        """Перевірка чи вистачає залишку на складі"""
        return self.wine.stock < self.quantity

    @property
    def is_own_wine(self) -> bool:
        """Перевірка чи належить це вино самому покупцеві"""
        return bool(self.cart.user_id and self.wine.sommelier_id == self.cart.user_id)

    @property
    def is_available(self) -> bool:
        """Товар доступний до покупки тільки якщо сомельє активний, є залишок і це не власний лот"""
        return bool(
            not self.is_sommelier_suspended
            and not self.is_out_of_stock
            and not self.is_own_wine
            and self.wine.is_active
        )


class Order(models.Model):
    """Замовлення покупця на маркетплейсі Wine Vault"""

    public_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
        verbose_name="Публічний ідентифікатор",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
        verbose_name="Покупець (акаунт)",
    )
    buyer_name = models.CharField(
        max_length=150,
        verbose_name="ПІБ отримувача",
    )
    buyer_email = models.EmailField(
        verbose_name="Електронна пошта",
    )
    buyer_phone = models.CharField(
        max_length=30,
        verbose_name="Номер телефону",
    )
    delivery_method = models.CharField(
        max_length=30,
        choices=DeliveryMethod.choices,
        default=DeliveryMethod.NOVA_POSHTA_BRANCH,
        verbose_name="Спосіб доставки",
    )
    city = models.CharField(
        max_length=100,
        verbose_name="Місто доставки",
    )
    destination = models.CharField(
        max_length=255,
        verbose_name="Відділення / Поштомат / Адреса",
        help_text="Номер відділення Нової Пошти, поштомату або повна адреса доставки",
    )
    notes = models.TextField(
        blank=True,
        verbose_name="Примітки до замовлення",
    )
    tracking_number = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Номер ТТН експрес-доставки",
        help_text="Заповнюється після відправки замовлення сомельє",
    )
    status = models.CharField(
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.PENDING,
        db_index=True,
        verbose_name="Статус замовлення",
    )
    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Загальна сума",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Час створення",
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Час оновлення",
    )

    if TYPE_CHECKING:
        items: RelatedManager[OrderItem]

    class Meta:
        verbose_name = "Замовлення"
        verbose_name_plural = "Замовлення"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"Замовлення #{self.pk} ({self.buyer_name}) — {self.total_price} грн"

    def get_absolute_url(self) -> str:
        return reverse("order-detail", kwargs={"public_id": self.public_id})


class OrderItem(models.Model):
    """Фіксований знімок купленої пляшки на момент оформлення замовлення"""

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Замовлення",
    )
    wine = models.ForeignKey(
        Wine,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
        verbose_name="Пляшка вина",
    )
    wine_title = models.CharField(
        max_length=255,
        verbose_name="Назва вина (знімок)",
    )
    winery_name = models.CharField(
        max_length=255,
        verbose_name="Шато / Виноробня (знімок)",
    )
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Ціна за одиницю",
    )
    quantity = models.PositiveIntegerField(
        default=1,
        verbose_name="Кількість",
    )
    subtotal = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Сума позиції",
    )

    class Meta:
        verbose_name = "Позиція замовлення"
        verbose_name_plural = "Позиції замовлення"

    def __str__(self) -> str:
        return f"{self.wine_title} ({self.quantity} шт.)"
