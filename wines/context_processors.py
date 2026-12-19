from __future__ import annotations

from typing import Any

from django.http import HttpRequest

from accounts.models import ChiefInquiry, InquiryStatus, Role, SommelierProfile

from .models import WineQuestion


def notifications_context(request: HttpRequest) -> dict[str, Any]:
    """Глобальний контекст-процесор лічильників сповіщень у шапці сайту"""
    if not request.user.is_authenticated:
        return {
            "user_notifications_count": 0,
            "maitre_moderation_count": 0,
            "sommelier_pending_questions_count": 0,
            "buyer_answered_questions_count": 0,
        }

    user = request.user
    profile = getattr(user, "profile", None)
    is_super = bool(getattr(user, "is_superuser", False))

    sommelier_questions = 0
    sommelier_appeal_updates = 0
    if profile and profile.is_sommelier:
        sommelier_questions = WineQuestion.objects.filter(
            wine__sommelier=user,
            is_answered=False,
        ).count()
        sommelier_appeal_updates = ChiefInquiry.objects.filter(
            sommelier=user,
            status__in=[InquiryStatus.RESOLVED, InquiryStatus.REJECTED],
            is_read_by_sommelier=False,
        ).count()

    buyer_answers = WineQuestion.objects.filter(
        sender=user,
        is_answered=True,
        is_read_by_buyer=False,
    ).count()

    user_notifications_count = (
        sommelier_questions + sommelier_appeal_updates + buyer_answers
    )

    maitre_moderation_count = 0
    if is_super or (profile and profile.is_chief_sommelier):
        pending_appeals = ChiefInquiry.objects.filter(
            status__in=[InquiryStatus.PENDING, InquiryStatus.UNDER_REVIEW],
        ).count()
        pending_sommeliers = SommelierProfile.objects.filter(
            role=Role.SOMMELIER,
            is_suspended=True,
            suspension_reason="Очікує верифікації Метра",
        ).count()
        maitre_moderation_count = pending_appeals + pending_sommeliers

    return {
        "user_notifications_count": user_notifications_count,
        "maitre_moderation_count": maitre_moderation_count,
        "sommelier_pending_questions_count": sommelier_questions,
        "buyer_answered_questions_count": buyer_answers,
    }
