from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)
User = get_user_model()


def clean_email_subject(subject: str) -> str:
    """Захист від ін'єкцій email-заголовків (header injection)"""
    return " ".join(subject.replace("\r", " ").replace("\n", " ").split()).strip()


def send_vault_email(
    subject: str,
    recipient_list: list[str],
    template_name: str,
    context: dict[str, Any],
    attachments: list[tuple[str, bytes, str]] | None = None,
    max_retries: int = 3,
) -> bool:
    """
    Базова службова функція відправки брендованих HTML-листів маркетплейсу.
    Підтримує механізм повторних спроб (retry), прикріплення вкладень (PDF) та fallback на текст.
    """
    cleaned_recipients = [r.strip() for r in recipient_list if r and r.strip()]
    if not cleaned_recipients:
        logger.warning("Спроба відправки email без валідних отримувачів: %s", subject)
        return False

    sanitized_subject = clean_email_subject(subject)
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "Wine Vault <noreply@wine-vault.local>")
    site_url = getattr(settings, "SITE_URL", "https://wine-vault.up.railway.app")

    email_context = {
        **context,
        "site_url": site_url,
    }

    try:
        html_content = render_to_string(template_name, email_context)
        text_content = strip_tags(html_content)

        msg = EmailMultiAlternatives(
            subject=sanitized_subject,
            body=text_content,
            from_email=from_email,
            to=cleaned_recipients,
        )
        msg.attach_alternative(html_content, "text/html")

        if attachments:
            for filename, content, mimetype in attachments:
                msg.attach(filename, content, mimetype)

        for attempt in range(1, max_retries + 1):
            try:
                msg.send(fail_silently=False)
                logger.info(
                    "Успішно надіслано email '%s' на %s (спроба %d/%d)",
                    sanitized_subject,
                    cleaned_recipients,
                    attempt,
                    max_retries,
                )
                return True
            except Exception as send_err:
                if attempt < max_retries:
                    logger.warning(
                        "Помилка відправки email '%s' (спроба %d/%d): %s. Повторна спроба...",
                        sanitized_subject,
                        attempt,
                        max_retries,
                        send_err,
                    )
                else:
                    raise send_err
        return False
    except Exception as exc:
        logger.error(
            "Остаточна помилка при відправці email '%s' на %s після %d спроб: %s",
            sanitized_subject,
            cleaned_recipients,
            max_retries,
            exc,
        )
        return False


def notify_sommelier_new_question(question: Any) -> None:
    """Сповіщення автора-сомельє про нове запитання від покупця щодо пляшки"""
    sommelier = getattr(question.wine, "sommelier", None)
    if not sommelier or not sommelier.email:
        return

    def _send() -> None:
        send_vault_email(
            subject=f"Нове запитання щодо вашого вина «{question.wine.title}»",
            recipient_list=[sommelier.email],
            template_name="emails/sommelier_question.html",
            context={
                "sommelier": sommelier,
                "question": question,
            },
        )

    transaction.on_commit(_send)


def notify_maitre_new_inquiry(inquiry: Any) -> None:
    """Сповіщення Метра (Головного Сомельє / Суперюзерів) про нову апеляцію"""
    recipients = list(
        User.objects.filter(is_superuser=True, email__isnull=False)
        .exclude(email="")
        .values_list("email", flat=True)
    )

    # Також додаємо користувачів із роллю CHIEF_SOMMELIER
    chief_emails = list(
        User.objects.filter(profile__role="chief_sommelier", email__isnull=False)
        .exclude(email="")
        .values_list("email", flat=True)
    )
    all_recipients = list(set(recipients + chief_emails))

    if not all_recipients:
        return

    def _send() -> None:
        send_vault_email(
            subject=f"Нова апеляція сомельє: {inquiry.subject}",
            recipient_list=all_recipients,
            template_name="emails/chief_inquiry_notice.html",
            context={
                "inquiry": inquiry,
            },
        )

    transaction.on_commit(_send)


def notify_sommelier_inquiry_resolution(inquiry: Any) -> None:
    """Сповіщення сомельє про офіційну резолюцію Метра за його апеляцією"""
    sommelier = inquiry.sommelier
    if not sommelier or not sommelier.email:
        return

    def _send() -> None:
        send_vault_email(
            subject=f"Резолюція Головного Сомельє за апеляцією «{inquiry.subject}»",
            recipient_list=[sommelier.email],
            template_name="emails/inquiry_resolution.html",
            context={
                "inquiry": inquiry,
            },
        )

    transaction.on_commit(_send)


def notify_buyer_question_answered(question: Any) -> None:
    """Сповіщення покупця про відповідь сомельє на його запитання"""
    if not getattr(question, "sender_email", None):
        return

    def _send() -> None:
        send_vault_email(
            subject=f"Відповідь сомельє щодо вина «{question.wine.title}»",
            recipient_list=[question.sender_email],
            template_name="emails/buyer_answer.html",
            context={
                "question": question,
            },
        )

    transaction.on_commit(_send)

