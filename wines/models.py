import io
import logging
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from django.db.models.manager import RelatedManager

    from .models import WineQuestion, WineStory

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.utils.text import slugify
from PIL import Image

from accounts.error_logging import log_system_error

logger = logging.getLogger(__name__)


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
    """Валідатор зображення: формати JPG/PNG/WEBP/JFIF, ліміт 15 МБ"""
    if not image_file:
        return
    max_size = 15 * 1024 * 1024
    if hasattr(image_file, "size") and image_file.size > max_size:
        raise ValidationError("Розмір фотографії не може перевищувати 15 МБ.")
    ext = Path(str(getattr(image_file, "name", ""))).suffix.lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp", ".jfif", ".pjpeg", ".pjp"]:
        raise ValidationError("Дозволені лише формати JPG, PNG, WEBP або JFIF.")


def _optimize_image_file(image_field: Any, max_dimension: int = 1600) -> None:
    """Оптимізує завантажене зображення: масштабує та стискає якість через Pillow"""
    if not image_field or getattr(image_field, "_committed", True):
        return
    try:
        if not hasattr(image_field, "file"):
            return

        image_field.file.seek(0)
        with Image.open(image_field.file) as img:
            needs_processing = (
                img.width > max_dimension
                or img.height > max_dimension
                or getattr(image_field.file, "size", 0) > 1024 * 1024
            )
            if not needs_processing:
                return

            if img.width > max_dimension or img.height > max_dimension:
                img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

            format_name = "JPEG"
            ext = Path(str(getattr(image_field, "name", ""))).suffix.lower()
            if ext == ".png":
                format_name = "PNG"
            elif ext == ".webp":
                format_name = "WEBP"
            else:
                if img.mode in ("RGBA", "P"):
                    img = img.convert("RGB")

            output = io.BytesIO()
            if format_name in ("JPEG", "WEBP"):
                img.save(output, format=format_name, quality=85, optimize=True)
            else:
                img.save(output, format=format_name, optimize=True)
            output.seek(0)

            image_field.file = ContentFile(
                output.read(), name=str(getattr(image_field, "name", "image.jpg"))
            )
    except Exception as exc:
        # У разі збою Pillow логуємо інцидент для Технічного адміна і зберігаємо оригінал
        log_system_error(
            source="wines.models._optimize_image_file",
            message=f"Помилка оптимізації зображення '{getattr(image_field, 'name', '')}': {exc}",
            exc=exc,
            level="WARNING",
        )


class Wine(models.Model):
    """Модель крафтової пляшки вина авторського виробництва"""

    if TYPE_CHECKING:
        questions: RelatedManager[WineQuestion]
        featured_stories: RelatedManager[WineStory]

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
        help_text="Формати: JPG, PNG, WEBP, JFIF (макс. 15 МБ). Автоматична оптимізація розміру.",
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
    def has_real_image(self) -> bool:
        """Перевіряє, чи файл фото пляшки дійсно завантажено і він існує на диску"""
        if not self.image:
            return False
        try:
            return bool(self.image.name and self.image.storage.exists(self.image.name))
        except Exception:
            return False

    @property
    def get_image_url(self) -> str:
        """Повертає URL завантаженого фото, або порожній рядок якщо фото відсутнє"""
        if self.has_real_image:
            try:
                return self.image.url
            except ValueError as exc:
                logger.warning("Помилка отримання URL зображення: %s", exc)
        return ""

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
            year_str = str(self.year)
            if base_slug.endswith(f"-{year_str}") or base_slug == year_str:
                self.slug = f"{base_slug}-{short_uuid}"
            else:
                self.slug = f"{base_slug}-{year_str}-{short_uuid}"
        if self.image:
            _optimize_image_file(self.image)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.title} ({self.year}) - {self.winery}"

    def get_absolute_url(self) -> str:
        return reverse("wine-detail", kwargs={"slug": self.slug})


class StoryCategory(models.TextChoices):
    TRIVIA = "trivia", "А чи ви знали?.."
    PAIRING = "pairing", "Гастрономічні поєднання"
    HISTORY = "history", "Історія шато та виноробства"
    TIPS = "tips", "Поради Головного Сомельє"


class WineStory(models.Model):
    """Експертні замітки та історії Головного Сомельє (Ітерація 4)"""

    if TYPE_CHECKING:
        def get_category_display(self) -> str: ...

    title = models.CharField(
        max_length=200,
        verbose_name="Заголовок статті",
        help_text="Привабливий заголовок винної історії",
    )
    slug = models.SlugField(
        max_length=255,
        unique=True,
        blank=True,
        db_index=True,
        verbose_name="URL-слаг",
    )
    category = models.CharField(
        max_length=40,
        choices=StoryCategory.choices,
        default=StoryCategory.TRIVIA,
        verbose_name="Категорія",
    )
    summary = models.CharField(
        max_length=300,
        verbose_name="Короткий анонс",
        help_text="Короткий зміст для вітрини та карток (до 300 символів)",
    )
    content = models.TextField(
        verbose_name="Повний текст статті",
        help_text="Зміст експертної статті від Метра",
    )
    cover_image = models.ImageField(
        upload_to="stories/%Y/%m/",
        blank=True,
        null=True,
        validators=[_validate_wine_image],
        verbose_name="Обкладинка статті",
        help_text="Формати: JPG, PNG, WEBP, JFIF (макс. 15 МБ). Автоматична оптимізація розміру.",
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="wine_stories",
        verbose_name="Автор (Метр)",
    )
    featured_wine = models.ForeignKey(
        Wine,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="featured_stories",
        verbose_name="Рекомендоване вино",
        help_text="Пляшка з колекції, рекомендована до цієї статті",
    )
    is_published = models.BooleanField(
        default=True,
        db_index=True,
        verbose_name="Опубліковано у відкритому доступі",
        help_text=(
            "Якщо позначено — стаття видима для всіх гостей. "
            "Якщо знято — зберігається як приватна чернетка."
        ),
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата публікації",
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Дата оновлення",
    )

    class Meta:
        verbose_name = "Винна історія"
        verbose_name_plural = "Винні історії та факти"
        ordering = ("-created_at",)

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            clean_title = _transliterate(self.title)
            base_slug = slugify(clean_title) or "story"
            short_uuid = uuid.uuid4().hex[:8]
            self.slug = f"{base_slug}-{short_uuid}"
        if self.cover_image:
            _optimize_image_file(self.cover_image)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.title} [{self.get_category_display()}]"

    def get_absolute_url(self) -> str:
        return reverse("blog-detail", kwargs={"slug": self.slug})

    @property
    def has_real_cover(self) -> bool:
        """Перевіряє, чи файл обкладинки статті дійсно завантажено і він існує на диску"""
        if not self.cover_image:
            return False
        try:
            return bool(
                self.cover_image.name and self.cover_image.storage.exists(self.cover_image.name)
            )
        except Exception:
            return False

    @property
    def get_cover_url(self) -> str:
        """Повертає URL реального завантаженого медіа або порожній рядок"""
        if self.has_real_cover:
            try:
                return self.cover_image.url
            except ValueError as exc:
                logger.warning("Помилка отримання URL зображення: %s", exc)
        return ""

    @property
    def formatted_content(self) -> str:
        """Форматує текст статті за схемою: h3 підзаголовки, абзаци p та цитати"""
        if not self.content:
            return ""

        raw_blocks = re.split(r"\n\s*\n", self.content.strip())
        html_blocks: list[str] = []

        for block in raw_blocks:
            block = block.strip()
            if not block:
                continue

            # 1. Підзаголовок Markdown (### ...) або h2 (## ...)
            m_h3 = re.match(r"^#{2,3}\s+(.+)$", block)
            # 2. Короткий окремий рядок без розділових знаків (підзаголовок)
            is_implicit_sub = (
                len(block.splitlines()) == 1
                and len(block) < 70
                and not block.endswith((".", ",", ";", ":", "!", "?"))
                and not block.startswith(("<", "http", "www", "&"))
            )

            if m_h3:
                h_text = escape(m_h3.group(1).strip())
                html_blocks.append(f'<h3 class="story-article__subtitle">{h_text}</h3>')
            elif is_implicit_sub:
                h_text = escape(block)
                html_blocks.append(f'<h3 class="story-article__subtitle">{h_text}</h3>')
            elif block.startswith(">"):
                quote_text = escape(block.lstrip("> \t"))
                html_blocks.append(
                    f'<blockquote class="story-article__quote">{quote_text}</blockquote>'
                )
            else:
                p_text = escape(block).replace("\n", "<br>")
                html_blocks.append(f'<p class="story-article__paragraph">{p_text}</p>')

        return mark_safe("\n".join(html_blocks))


class WineQuestion(models.Model):
    """
    Запитання покупця або гостя до автора-сомельє щодо пляшки вина (Ітерація 5):
    Форма «Покупець ➔ Сомельє» для дегустаційних консультацій.
    """

    wine = models.ForeignKey(
        Wine,
        on_delete=models.CASCADE,
        related_name="questions",
        verbose_name="Пляшка вина",
    )
    sender = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="wine_questions_sent",
        verbose_name="Покупець (якщо зареєстрований)",
    )
    sender_name = models.CharField(
        max_length=120,
        verbose_name="Ім'я поціновувача",
        help_text="Як до вас звертатися сомельє",
    )
    sender_email = models.EmailField(
        verbose_name="Контактний Email",
        help_text="На цю пошту надійде відповідь сомельє",
    )
    question = models.TextField(
        verbose_name="Ваше запитання до майстра",
        help_text="Особливості вінтажу, правила декантації, температура подачі або пейринг",
    )
    answer = models.TextField(
        blank=True,
        verbose_name="Відповідь сомельє",
    )
    is_answered = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name="Відповідь надано",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата запитання",
    )
    answered_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Дата відповіді",
    )
    is_read_by_buyer = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name="Відповідь переглянуто покупцем",
    )

    class Meta:
        verbose_name = "Запитання до сомельє"
        verbose_name_plural = "Запитання покупців до сомельє"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"Запитання до «{self.wine.title}» від {self.sender_name}"

