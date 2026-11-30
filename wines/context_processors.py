from __future__ import annotations

from typing import Any

from django.http import HttpRequest

from .models import WineQuestion


def notifications_context(request: HttpRequest) -> dict[str, Any]:
    """Глобальний контекст-процесор лічильників повідомлень для сомельє та покупців"""
    if not request.user.is_authenticated:
        return {
            "sommelier_pending_questions_count": 0,
            "buyer_answered_questions_count": 0,
        }

    user = request.user
    profile = getattr(user, "profile", None)

    sommelier_count = 0
    if profile and profile.is_sommelier:
        sommelier_count = WineQuestion.objects.filter(
            wine__sommelier=user,
            is_answered=False,
        ).count()

    buyer_count = 0
    if profile and not profile.is_sommelier:
        buyer_count = WineQuestion.objects.filter(
            sender=user,
            is_answered=True,
        ).count()

    return {
        "sommelier_pending_questions_count": sommelier_count,
        "buyer_answered_questions_count": buyer_count,
    }
