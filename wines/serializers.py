"""
DRF Serializers for Wines and WineStories (Iteration 9).
"""

from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from .models import Wine, WineStory


class WineSerializer(serializers.ModelSerializer[Wine]):
    """Серіалізатор пляшок авторського вина для REST API"""

    sommelier_name = serializers.ReadOnlyField(source="sommelier.username")
    sommelier_winery = serializers.ReadOnlyField(source="sommelier.profile.winery_name")
    public_id = serializers.UUIDField(read_only=True)
    slug = serializers.SlugField(read_only=True)
    image_url = serializers.ReadOnlyField(source="get_image_url")

    class Meta:
        model = Wine
        fields = (
            "public_id",
            "slug",
            "title",
            "winery",
            "region",
            "year",
            "wine_type",
            "grape",
            "price",
            "stock",
            "rating",
            "master_rating",
            "tasting_notes",
            "image",
            "image_url",
            "sommelier_name",
            "sommelier_winery",
            "is_active",
            "created_at",
        )
        read_only_fields = (
            "public_id",
            "slug",
            "master_rating",
            "is_active",
            "created_at",
            "sommelier_name",
            "sommelier_winery",
            "image_url",
        )

    def validate_price(self, value: Decimal) -> Decimal:
        if value <= Decimal("0.00"):
            raise serializers.ValidationError("Ціна вина повинна бути більшою за нуль.")
        return value

    def validate_year(self, value: int) -> int:
        current_year = timezone.now().year
        if value < 1900 or value > current_year:
            raise serializers.ValidationError(
                f"Рік врожаю повинен бути в межах від 1900 до {current_year}."
            )
        return value

    def validate_rating(self, value: int) -> int:
        if value < 1 or value > 100:
            raise serializers.ValidationError("Рейтинг повинен бути в межах від 1 до 100.")
        return value

    def validate_stock(self, value: int) -> int:
        if value < 0:
            raise serializers.ValidationError("Залишок на складі не може бути від'ємним.")
        return value


class WineStorySerializer(serializers.ModelSerializer[WineStory]):
    """Серіалізатор експертних статей та винних заміток Метра (WineStory)"""

    author_name = serializers.ReadOnlyField(source="author.username")
    featured_wine_title = serializers.ReadOnlyField(source="featured_wine.title")
    slug = serializers.SlugField(read_only=True)

    class Meta:
        model = WineStory
        fields = (
            "id",
            "slug",
            "title",
            "category",
            "summary",
            "content",
            "cover_image",
            "featured_wine",
            "featured_wine_title",
            "author_name",
            "is_published",
            "created_at",
        )
        read_only_fields = ("id", "slug", "created_at", "author_name", "featured_wine_title")
