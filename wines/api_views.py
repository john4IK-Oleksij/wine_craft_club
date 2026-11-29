"""
REST API ViewSets for Wines and Stories (Iteration 9).
"""

from typing import Any

from django.db.models import Q, QuerySet
from rest_framework import viewsets

from config.permissions import IsActiveSommelierOrReadOnly, IsChiefSommelierOrAdminOrReadOnly

from .models import Wine, WineStory
from .serializers import WineSerializer, WineStorySerializer


class WineViewSet(viewsets.ModelViewSet[Wine]):
    """
    REST API ViewSet для перегляду та керування винами:
    - GET /api/v1/wines/ — список активних пляшок доступних для продажу
    - GET /api/v1/wines/{slug}/ — деталь картини вина
    - POST /api/v1/wines/ — створення (тільки для незаблокованих сомельє)
    - PUT/PATCH/DELETE /api/v1/wines/{slug}/ — BOLA: тільки автор-сомельє або адмін
    """

    serializer_class = WineSerializer
    lookup_field = "slug"
    permission_classes = [IsActiveSommelierOrReadOnly]

    def get_queryset(self) -> QuerySet[Wine]:
        user = self.request.user
        base_qs = Wine.objects.select_related("sommelier", "sommelier__profile")

        if user.is_authenticated and (user.is_staff or user.is_superuser):
            return base_qs.all()

        if user.is_authenticated:
            # Сомельє бачить активні незаморожені вина + всі власні пляшки
            return base_qs.filter(
                (Q(is_active=True) & Q(sommelier__profile__is_suspended=False))
                | Q(sommelier=user)
            )

        # Публічний каталог: тільки активні вина від незаблокованих сомельє
        return base_qs.filter(is_active=True, sommelier__profile__is_suspended=False)

    def perform_create(self, serializer: Any) -> None:
        serializer.save(sommelier=self.request.user)


class WineStoryViewSet(viewsets.ModelViewSet[WineStory]):
    """
    REST API ViewSet для експертних заміток Метра «А чи ви знали?..»:
    - GET /api/v1/stories/ — каталог опублікованих статей
    - GET /api/v1/stories/{slug}/ — читання статті
    - POST /api/v1/stories/ — створення статті (тільки Role.CHIEF_SOMMELIER або адмін)
    - PUT/PATCH/DELETE /api/v1/stories/{slug}/ — редагування (автор або адмін)
    """

    serializer_class = WineStorySerializer
    lookup_field = "slug"
    permission_classes = [IsChiefSommelierOrAdminOrReadOnly]

    def get_queryset(self) -> QuerySet[WineStory]:
        user = self.request.user
        base_qs = WineStory.objects.select_related("author", "featured_wine")

        if user.is_authenticated:
            profile = getattr(user, "profile", None)
            is_chief = bool(profile and profile.is_chief_sommelier)
            if user.is_staff or user.is_superuser or is_chief:
                return base_qs.all()

        return base_qs.filter(is_published=True)

    def perform_create(self, serializer: Any) -> None:
        serializer.save(author=self.request.user)
