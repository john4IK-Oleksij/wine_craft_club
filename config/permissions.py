"""
API Permissions and BOLA/IDOR protection for Wine Vault (Iteration 9).
"""

from typing import Any

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from accounts.models import Role


class IsActiveSommelierOrReadOnly(BasePermission):
    """
    Дозволяє читання будь-кому.
    Створення та редагування дозволено тільки активним сомельє (без блокування ліцензії).
    """

    def has_permission(self, request: Request, view: APIView) -> bool:
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_staff or user.is_superuser:
            return True
        profile = getattr(user, "profile", None)
        if not profile:
            return False
        if profile.is_suspended:
            return False
        return bool(profile.is_sommelier or profile.is_chief_sommelier)

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_staff or user.is_superuser:
            return True
        profile = getattr(user, "profile", None)
        if profile and profile.is_suspended:
            return False
        # Тільки автор вина або адміністратор/метр може редагувати
        sommelier = getattr(obj, "sommelier", None)
        return sommelier == user


class IsChiefSommelierOrAdminOrReadOnly(BasePermission):
    """
    Дозволяє створення та редагування винних історій виключно Метру льоху або Адміністратору.
    """

    def has_permission(self, request: Request, view: APIView) -> bool:
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_staff or user.is_superuser:
            return True
        profile = getattr(user, "profile", None)
        if not profile or profile.is_suspended:
            return False
        return bool(profile.role == Role.CHIEF_SOMMELIER or profile.is_chief_sommelier)

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_staff or user.is_superuser:
            return True
        author = getattr(obj, "author", None)
        return author == user


class IsOwnerOrStaff(BasePermission):
    """
    BOLA/IDOR захист: об'єкт доступний виключно його власнику (або персоналу/адміну).
    """

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_staff or user.is_superuser:
            return True
        owner = getattr(obj, "user", None)
        return owner == user
