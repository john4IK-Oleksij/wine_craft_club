from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from accounts.error_logging import log_system_error


def _render_error(
    request: HttpRequest,
    status_code: int,
    title: str,
    message: str,
) -> HttpResponse:
    return render(
        request,
        "errors.html",
        {
            "error_code": status_code,
            "error_title": title,
            "error_message": message,
        },
        status=status_code,
    )


def custom_400_view(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return _render_error(
        request,
        400,
        "Некоректний запит",
        "Сервер не зміг обробити ваш запит. Перевірте введені дані та спробуйте ще раз.",
    )


def custom_403_view(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return _render_error(
        request,
        403,
        "Доступ обмежено",
        "У вас недостатньо прав для перегляду цієї сторінки або виконання цієї дії.",
    )


def custom_404_view(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return _render_error(
        request,
        404,
        "Пляшку або сторінку не знайдено",
        "Можливо, цей вінтаж уже розпродано або посилання застаріло. Поверніться до нашої вітрини.",
    )


def custom_500_view(request: HttpRequest) -> HttpResponse:
    log_system_error(
        source="config.views.custom_500_view",
        message="Внутрішня помилка сервера (HTTP 500)",
        request=request,
        level="ERROR",
    )
    return _render_error(
        request,
        500,
        "Тимчасова технічна пауза у льоху",
        "Сталася непередбачена помилка сервера. "
        "Ми вже зафіксували інцидент у журналі технічного адміністратора.",
    )
