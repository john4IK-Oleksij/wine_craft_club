from datetime import datetime, timezone

from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from django.db import models

_phone_validator = RegexValidator(
    regex=r"^\+?[0-9\s\-()]{9,20}$",
    message="Введіть коректний номер телефону (наприклад: +380501234567)",
)


def _current_utc_time() -> datetime:
    """Повертає поточний час у UTC для відсічки токенів"""
    return datetime.now(timezone.utc)


class Role(models.TextChoices):
    BUYER = "buyer", "Покупець / Гість"
    SOMMELIER = "sommelier", "Сомельє / Винороб"
    CHIEF_SOMMELIER = "chief", "Головний сомельє (Метр)"
    ADMIN = "admin", "Адміністратор системи"


class SommelierProfile(models.Model):
    """
    Розширений профіль користувача для багаторівневої системи ролей (RBAC),
    статусу ліцензії сомельє та корпоративної безпеки (JWT-відсічка).
    """

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="Користувач",
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.BUYER,
        verbose_name="Роль у системі",
        help_text="Визначає рівень доступу: Покупець, Сомельє, Метр або Адмін",
    )
    is_suspended = models.BooleanField(
        default=False,
        verbose_name="Ліцензію призупинено",
        help_text="М'яке блокування сомельє за порушення правил дегустації чи фальсифікацію",
    )
    suspension_reason = models.TextField(
        blank=True,
        verbose_name="Причина призупинення ліцензії",
        help_text="Офіційне пояснення від Метра або Адміністратора",
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        validators=[_phone_validator],
        verbose_name="Номер телефону",
        help_text="Контактний телефон для підтвердження та доставки замовлень",
    )
    is_subscribed = models.BooleanField(
        default=False,
        verbose_name="Маркетингова розсилка",
        help_text="Згода покупця на винні дайджести (тільки для покупців)",
    )
    winery_name = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Назва шато / виноробні",
    )
    bio = models.TextField(
        blank=True,
        verbose_name="Біографія та філософія виноробства",
    )
    tokens_valid_from = models.DateTimeField(
        default=_current_utc_time,
        verbose_name="Токени дійсні з",
        help_text=(
            "Часова мітка для миттєвої відсічки вкрадених JWT-токенів "
            "при зміні пароля або блокуванні"
        ),
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата створення",
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Дата оновлення",
    )

    class Meta:
        verbose_name = "Профіль сомельє / користувача"
        verbose_name_plural = "Профілі сомельє / користувачів"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        username = getattr(self.user, "username", "")
        return f"{username} [{self.role_label}]"

    @property
    def role_label(self) -> str:
        """Повертає людиночитану назву ролі для шаблонів та Pylance"""
        try:
            return Role(str(self.role)).label
        except (ValueError, KeyError):
            return str(self.role)

    @property
    def is_chief_sommelier(self) -> bool:
        """Перевіряє чи є користувач Головним сомельє або Адміном"""
        is_super = bool(getattr(self.user, "is_superuser", False))
        return self.role in (Role.CHIEF_SOMMELIER, Role.ADMIN) or is_super

    @property
    def is_sommelier(self) -> bool:
        """Перевіряє чи є користувач виноробом або має вищі права"""
        is_staff = bool(getattr(self.user, "is_staff", False))
        is_super = bool(getattr(self.user, "is_superuser", False))
        return (
            self.role in (Role.SOMMELIER, Role.CHIEF_SOMMELIER, Role.ADMIN)
            or is_staff
            or is_super
        )

    @property
    def is_active_sommelier(self) -> bool:
        """Сомельє з дійсною не заблокованою ліцензією"""
        return self.is_sommelier and not self.is_suspended
