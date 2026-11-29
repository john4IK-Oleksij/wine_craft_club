import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.templatetags.static import static
from django.urls import reverse
from django.utils.text import slugify


def _current_year() -> int:
    """Повертає поточний рік у UTC для валідації вінтажу"""
    return datetime.now(timezone.utc).year


_CYRILLIC_TO_LATIN = {
    "а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e", "є": "ye",
    "ж": "zh", "з": "z", "и": "y", "і": "i", "ї": "yi", "й": "y", "к": "k", "л": "l",
    "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ь": "",
    "ю": "yu", "я": "ya", "’": "", "'": "",
}


def _transliterate(text: str) -> str:
    """Транслітерує кириличний текст у латиницю для SEO-slug"""
    return "".join(_CYRILLIC_TO_LATIN.get(ch, ch) for ch in text.lower())


def _validate_wine_image(image_file: Any) -> None:
    """Валідатор зображення: формати JPG/PNG/WEBP, ліміт 5 МБ"""
    if not image_file:
        return
    max_size = 5 * 1024 * 1024
    if hasattr(image_file, "size") and image_file.size > max_size:
        raise ValidationError("Розмір фотографії не може перевищувати 5 МБ.")
    ext = Path(str(getattr(image_file, "name", ""))).suffix.lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
        raise ValidationError("Дозволені лише формати JPG, PNG або WEBP.")


class Wine(models.Model):
    """Модель крафтової пляшки вина авторського виробництва"""

    WINE_TYPES = (
        ("red", "Червоне сухе"),
        ("white", "Біле сухе"),
        ("rose", "Рожеве"),
        ("sparkling", "Ігристе / Шампанське"),
        ("dessert", "Десертне / Кріплене"),
    )

    public_id = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        db_index=True,
        verbose_name="Публічний токен (Public-ID)",
    )
    slug = models.SlugField(
        max_length=255,
        unique=True,
        blank=True,
        verbose_name="SEO-посилання (Slug-UUID)",
    )
    title = models.CharField(max_length=200, verbose_name="Назва вина")
    winery = models.CharField(max_length=150, verbose_name="Виноробня / Шато")
    region = models.CharField(max_length=150, verbose_name="Регіон / Теруар")
    year = models.PositiveIntegerField(
        validators=[MinValueValidator(1900), MaxValueValidator(_current_year)],
        verbose_name="Рік врожаю",
    )
    wine_type = models.CharField(
        max_length=20,
        choices=WINE_TYPES,
        default="red",
        verbose_name="Тип вина",
    )
    grape = models.CharField(max_length=150, verbose_name="Сорт винограду")
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        verbose_name="Ціна (EUR)",
    )
    stock = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(0)],
        verbose_name="Залишок на складі",
        help_text="Кількість доступних пляшок для замовлення",
    )
    tasting_notes = models.TextField(blank=True, verbose_name="Дегустаційні нотатки")
    rating = models.PositiveSmallIntegerField(
        default=90,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        verbose_name="Рейтинг сомельє (1-100)",
    )
    master_rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        verbose_name="Оцінка Головного Сомельє (Метра)",
        help_text="Експертна оцінка якості від Метра льоху (1-100)",
    )
    image = models.ImageField(
        upload_to="wines/%Y/%m/",
        blank=True,
        null=True,
        validators=[_validate_wine_image],
        verbose_name="Фото пляшки (Railway Volume)",
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name="Активне для продажу",
    )

    # Прив'язка до автора/сомельє (серце авторизації)
    sommelier = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="wines",
        verbose_name="Автор-сомельє",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата додавання")

    @property
    def get_image_url(self) -> str:
        """Повертає URL реального завантаженого медіа або дефолтну заглушку бренду"""
        if self.image:
            try:
                return self.image.url
            except ValueError:
                pass
        return static("img/vins artisanaux.jpg")

    @property
    def is_in_stock(self) -> bool:
        """Перевіряє чи є вино в наявності на складі"""
        return self.stock > 0

    class Meta:
        verbose_name = "Пляшка вина"
        verbose_name_plural = "Винний льох"
        ordering = ("-created_at",)
        permissions = (
            ("view_all_wines", "Може переглядати винні колекції всіх сомельє"),
        )
        constraints = (
            models.UniqueConstraint(
                fields=["public_id"],
                name="unique_wine_public_id",
            ),
            models.CheckConstraint(
                condition=models.Q(price__gt=0),
                name="check_wine_price_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(stock__gte=0),
                name="check_wine_stock_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1) & models.Q(rating__lte=100),
                name="check_wine_rating_range",
            ),
            models.CheckConstraint(
                condition=models.Q(master_rating__isnull=True)
                | (models.Q(master_rating__gte=1) & models.Q(master_rating__lte=100)),
                name="check_wine_master_rating_range",
            ),
            models.CheckConstraint(
                condition=models.Q(year__gte=1900) & models.Q(year__lte=2100),
                name="check_wine_year_range",
            ),
        )

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            clean_title = _transliterate(self.title)
            base_slug = slugify(clean_title) or "wine"
            short_uuid = str(self.public_id)[:8]
            self.slug = f"{base_slug}-{self.year}-{short_uuid}"
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.title} ({self.year}) - {self.winery}"

    def get_absolute_url(self) -> str:
        return reverse("wine-detail", kwargs={"slug": self.slug})
