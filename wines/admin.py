from django.contrib import admin

from .models import Wine, WineQuestion, WineStory


@admin.register(Wine)
class WineAdmin(admin.ModelAdmin):
    """Адміністративна панель для обліку пляшок у Wine Vault"""

    list_display: tuple[str, ...] = (
        "title",
        "winery",
        "region",
        "year",
        "wine_type",
        "price",
        "stock",
        "rating",
        "master_rating",
        "is_active",
        "sommelier",
        "created_at",
    )
    list_filter: tuple[str, ...] = (
        "is_active",
        "wine_type",
        "year",
        "sommelier",
    )
    search_fields: tuple[str, ...] = (
        "title",
        "winery",
        "region",
        "grape",
        "slug",
    )
    readonly_fields: tuple[str, ...] = (
        "public_id",
        "slug",
        "created_at",
    )
    list_per_page: int = 25
    list_select_related: tuple[str, ...] = ("sommelier",)
    ordering: tuple[str, ...] = ("-created_at",)


@admin.register(WineStory)
class WineStoryAdmin(admin.ModelAdmin):
    """Адміністративна панель для винних історій Метра (Ітерація 4)"""

    list_display: tuple[str, ...] = (
        "title",
        "category",
        "author",
        "featured_wine",
        "is_published",
        "created_at",
    )
    list_filter: tuple[str, ...] = (
        "category",
        "is_published",
        "created_at",
        "author",
    )
    search_fields: tuple[str, ...] = (
        "title",
        "summary",
        "content",
        "slug",
    )
    readonly_fields: tuple[str, ...] = (
        "slug",
        "created_at",
        "updated_at",
    )
    list_per_page: int = 25
    list_select_related: tuple[str, ...] = ("author", "featured_wine")
    ordering: tuple[str, ...] = ("-created_at",)


@admin.register(WineQuestion)
class WineQuestionAdmin(admin.ModelAdmin):
    """Адміністративна панель для запитань покупців до сомельє (Ітерація 5)"""

    list_display: tuple[str, ...] = (
        "id",
        "wine",
        "sender_name",
        "sender_email",
        "is_answered",
        "created_at",
        "answered_at",
    )
    list_filter: tuple[str, ...] = (
        "is_answered",
        "created_at",
    )
    search_fields: tuple[str, ...] = (
        "wine__title",
        "sender_name",
        "sender_email",
        "question",
        "answer",
    )
    readonly_fields: tuple[str, ...] = (
        "created_at",
        "answered_at",
    )
    list_per_page: int = 25
    list_select_related: tuple[str, ...] = ("wine", "sender")
    ordering: tuple[str, ...] = ("-created_at",)


