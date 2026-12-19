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
    TECH_ADMIN = "tech_admin", "Технічний адміністратор"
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
        help_text="Визначає рівень доступу: Покупець, Сомельє, Метр, Технічний адмін або Адмін",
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
    def is_tech_admin(self) -> bool:
        """Перевіряє чи є користувач Технічним адміністратором або вище"""
        is_super = bool(getattr(self.user, "is_superuser", False))
        return self.role in (Role.TECH_ADMIN, Role.ADMIN) or is_super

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


class InquiryStatus(models.TextChoices):
    PENDING = "pending", "Очікує розгляду Метра"
    UNDER_REVIEW = "under_review", "На розгляді"
    RESOLVED = "resolved", "Розглянуто / Задоволено"
    REJECTED = "rejected", "Відхилено"


class ChiefInquiry(models.Model):
    """
    Апеляція або запит сомельє до Головного Сомельє (Метра):
    Прямий канал зв'язку при замороженні ліцензії (Soft Lock) чи суперечливих оцінках.
    """

    sommelier = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="chief_inquiries",
        verbose_name="Автор апеляції (сомельє)",
    )
    subject = models.CharField(
        max_length=200,
        verbose_name="Тема апеляції",
        help_text="Короткий опис причини звернення до Метра",
    )
    message = models.TextField(
        verbose_name="Текст звернення",
        help_text="Детальне пояснення ситуації або прохання зняти обмеження ліцензії",
    )
    status = models.CharField(
        max_length=20,
        choices=InquiryStatus.choices,
        default=InquiryStatus.PENDING,
        db_index=True,
        verbose_name="Статус розгляду",
    )
    maitre_response = models.TextField(
        blank=True,
        verbose_name="Офіційна відповідь Головного Сомельє",
        help_text="Резолюція Метра щодо результатів розгляду апеляції",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата подання",
    )
    resolved_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Дата резолюції",
    )
    is_read_by_sommelier = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name="Резолюцію переглянуто сомельє",
    )

    class Meta:
        verbose_name = "Апеляція до Метра"
        verbose_name_plural = "Апеляції та запити до Метра"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"Апеляція #{self.pk}: {self.subject} ({self.get_status_display()})"


class DeletedUser(User):
    """
    Проксі-модель для окремого відображення та аудиту GDPR-видалених
    і анонімізованих облікових записів у панелі адміністратора.
    """

    class Meta:
        proxy = True
        verbose_name = "Видалений користувач"
        verbose_name_plural = "Видалені користувачі (GDPR архів)"


class SystemErrorLog(models.Model):
    """Журнал системних помилок та падінь для Технічного адміністратора"""

    level = models.CharField(
        max_length=16,
        default="ERROR",
        db_index=True,
        verbose_name="Рівень",
    )
    source = models.CharField(
        max_length=120,
        db_index=True,
        verbose_name="Джерело / модуль",
    )
    path = models.CharField(
        max_length=300,
        blank=True,
        verbose_name="URL-шлях запиту",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="system_error_logs",
        verbose_name="Користувач",
    )
    message = models.TextField(verbose_name="Повідомлення про помилку")
    traceback_text = models.TextField(
        blank=True,
        verbose_name="Стек викликів (Traceback)",
    )
    is_resolved = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name="Вирішено",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name="Час фіксації",
    )

    class Meta:
        verbose_name = "Системна помилка"
        verbose_name_plural = "Журнал системних помилок (Тех. адмін)"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"[{self.level}] {self.source}: {self.message[:60]}"


