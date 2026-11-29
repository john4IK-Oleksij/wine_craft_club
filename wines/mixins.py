from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect

from .models import Wine


class OwnedWineMixin(LoginRequiredMixin):
    """
    Центральний захисний міксин:
    1. Вимагає обов'язкової автентифікації користувача.
    2. Дозволяє доступ до льоху виключно авторам-виноробам та сомельє.
    3. Ізолює вибірку: повертає виключно пляшки поточного користувача.
    """

    model = Wine

    def dispatch(
        self,
        request: HttpRequest,
        *args: Any,
        **kwargs: Any,
    ) -> HttpResponse:
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        profile = getattr(request.user, "profile", None)
        if not profile or not profile.is_sommelier:
            messages.info(
                request,
                "Особистий льох доступний лише для авторів вин та сомельє.",
            )
            return redirect("profile")

        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Wine]:
        return Wine.objects.filter(sommelier=self.request.user)


class ActiveSommelierRequiredMixin(OwnedWineMixin):
    """
    Захисний міксин відхилення дій для заблокованих сомельє (Soft Lock UX — Ітерація 5):
    Забороняє додавання нових вин та редагування пляшок, якщо дію ліцензії призупинено.
    """

    def dispatch(
        self,
        request: HttpRequest,
        *args: Any,
        **kwargs: Any,
    ) -> HttpResponse:
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        profile = getattr(request.user, "profile", None)
        if not profile or not profile.is_sommelier:
            messages.info(
                request,
                "Особистий льох доступний лише для авторів вин та сомельє.",
            )
            return redirect("profile")

        if profile.is_suspended:
            messages.error(
                request,
                "Дію вашої ліцензії сомельє призупинено. "
                "Операції з пляшками заблоковані до розгляду апеляції Головним Сомельє.",
            )
            return redirect("wine-list")

        return super().dispatch(request, *args, **kwargs)



class ChiefSommelierRequiredMixin(LoginRequiredMixin):
    """
    Захисний міксин для Головного Сомельє (Метра):
    Дозволяє доступ виключно:
    1. Автентифікованим користувачам.
    2. Користувачам з роллю Метра (Role.CHIEF_SOMMELIER, Role.ADMIN або is_superuser).
    """

    def dispatch(
        self,
        request: HttpRequest,
        *args: Any,
        **kwargs: Any,
    ) -> HttpResponse:
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        profile = getattr(request.user, "profile", None)
        is_super = bool(getattr(request.user, "is_superuser", False))
        is_chief = bool(profile and profile.is_chief_sommelier) or is_super

        if not is_chief:
            messages.error(
                request,
                "Цей розділ доступний виключно для Головного Сомельє (Метра).",
            )
            return redirect("blog")

        return super().dispatch(request, *args, **kwargs)

