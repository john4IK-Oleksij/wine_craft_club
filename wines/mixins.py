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
