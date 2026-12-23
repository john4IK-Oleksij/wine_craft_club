from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, cast

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView
from django.core.cache import cache
from django.db.models import QuerySet
from django.forms import BaseModelForm
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, TemplateView

from config.emails import (
    notify_maitre_new_inquiry,
    notify_sommelier_inquiry_resolution,
)

from .forms import (
    ChiefInquiryForm,
    MaitreResolutionForm,
    ProfileUpdateForm,
    VaultUserCreationForm,
)
from .models import ChiefInquiry, InquiryStatus, Role, SommelierProfile

logger = logging.getLogger("django.security")


class RateLimitedLoginView(LoginView):
    """Веб-вхід із захистом від брутфорсу (макс. 5 невдалих спроб за 5 хвилин з одного IP)"""

    MAX_ATTEMPTS: int = 5
    LOCKOUT_SECONDS: int = 300

    def _get_client_ip(self, request: HttpRequest) -> str:
        forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return str(request.META.get("REMOTE_ADDR", "unknown"))

    def _cache_key(self, request: HttpRequest) -> str:
        return f"vault_login_fail:{self._get_client_ip(request)}"

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        key = self._cache_key(request)
        attempts = int(cache.get(key, 0))
        if attempts >= self.MAX_ATTEMPTS:
            logger.warning(
                "Login rate limit exceeded for IP %s (attempts=%d)",
                self._get_client_ip(request),
                attempts,
            )
            messages.error(
                request,
                "Занадто багато невдалих спроб входу. Повторіть спробу через 5 хвилин.",
            )
            form = self.get_form()
            response = self.render_to_response(self.get_context_data(form=form))
            response.status_code = 429
            return response
        return super().post(request, *args, **kwargs)

    def form_valid(self, form: Any) -> HttpResponse:
        cache.delete(self._cache_key(self.request))
        return super().form_valid(form)

    def form_invalid(self, form: Any) -> HttpResponse:
        key = self._cache_key(self.request)
        attempts = int(cache.get(key, 0)) + 1
        cache.set(key, attempts, timeout=self.LOCKOUT_SECONDS)
        logger.warning(
            "Failed web login attempt %d/%d from IP %s",
            attempts,
            self.MAX_ATTEMPTS,
            self._get_client_ip(self.request),
        )
        return super().form_invalid(form)


class SignUpView(CreateView):
    """CBV реєстрації нового користувача маркетплейсу з автоматичним входом"""

    form_class = VaultUserCreationForm
    template_name = "registration/signup.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["next"] = self.request.POST.get("next") or self.request.GET.get("next", "")
        return context

    def form_valid(self, form: BaseModelForm[Any]) -> HttpResponse:
        user = cast(User, form.save())
        login(self.request, user)
        profile = getattr(user, "profile", None)
        if profile and profile.is_sommelier:
            messages.info(
                self.request,
                f"Вітаємо у Wine Vault, майстре {user.username}! Ваш профіль сомельє створено "
                "та передано на верифікацію Метру. Після схвалення відкриється публікація вин.",
            )
            return redirect("profile")

        messages.success(
            self.request,
            f"Вітаємо у клубі поціновувачів Wine Vault, {user.username}! "
            "Оберіть найкращі крафтові вінтажі на нашій вітрині.",
        )
        next_url = (self.request.POST.get("next") or self.request.GET.get("next", "")).strip()
        if next_url and url_has_allowed_host_and_scheme(
            url=next_url,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return redirect(next_url)
        return redirect("index")

    def form_invalid(self, form: BaseModelForm[Any]) -> HttpResponse:
        error_msgs: list[str] = []
        for field, errors in form.errors.items():
            for error in errors:
                field_label = (
                    form.fields[field].label
                    if field in form.fields and form.fields[field].label
                    else field
                )
                if field == "__all__":
                    error_msgs.append(str(error))
                else:
                    error_msgs.append(f"{field_label}: {error}")

        full_msg = (
            "Помилка реєстрації! " + "; ".join(error_msgs)
            if error_msgs
            else "Помилка реєстрації. Перевірте виділені поля."
        )
        messages.error(self.request, full_msg)
        return super().form_invalid(form)


class ProfileView(LoginRequiredMixin, TemplateView):
    """Особистий кабінет користувача з інформацією про роль та статус підписки"""

    template_name = "accounts/profile.html"

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        context = super().get_context_data(**kwargs)
        user = cast(User, self.request.user)
        profile = getattr(user, "profile", None)
        context["profile"] = profile

        # Для сомельє: додаємо історію апеляцій та вхідні запитання покупців
        from wines.models import WineQuestion

        if profile and profile.is_sommelier:
            context["inquiries"] = (
                ChiefInquiry.objects.filter(sommelier=user).order_by("-created_at")[:5]
            )
            # Вхідні запитання щодо пляшок сомельє
            context["incoming_questions"] = (
                WineQuestion.objects.filter(wine__sommelier=user)
                .select_related("wine")
                .order_by("-created_at")[:5]
            )

        # Власні запитання користувача до інших сомельє та їхні відповіді
        my_questions = list(
            WineQuestion.objects.filter(sender=user)
            .select_related("wine", "wine__sommelier")
            .order_by("-created_at")[:10]
        )
        unread_answer_ids = {
            q.pk for q in my_questions if q.is_answered and not q.is_read_by_buyer
        }
        if unread_answer_ids:
            WineQuestion.objects.filter(pk__in=unread_answer_ids).update(
                is_read_by_buyer=True
            )
        context["my_questions"] = my_questions
        context["unread_answer_ids"] = unread_answer_ids

        # Історія власних замовлень користувача (для всіх ролей: покупець, сомельє, Метр, адмін)
        from orders.models import Order

        context["user_orders"] = (
            Order.objects.filter(user=user)
            .prefetch_related("items")
            .order_by("-created_at")[:15]
        )

        if "profile_form" not in context:
            context["profile_form"] = ProfileUpdateForm(
                user=user,
                initial={
                    "email": user.email,
                    "phone": getattr(profile, "phone", "") if profile else "",
                    "winery_name": getattr(profile, "winery_name", "") if profile else "",
                    "is_subscribed": getattr(profile, "is_subscribed", False) if profile else False,
                },
            )

        # Для Головного Сомельє та Адміна: статистика черги апеляцій
        is_super = bool(getattr(user, "is_superuser", False))
        if is_super or (profile and profile.is_chief_sommelier):
            context["pending_inquiries_count"] = ChiefInquiry.objects.filter(
                status=InquiryStatus.PENDING
            ).count()
            context["suspended_sommeliers_count"] = SommelierProfile.objects.filter(
                is_suspended=True
            ).count()

        return context

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        user = cast(User, request.user)
        profile = getattr(user, "profile", None)
        form = ProfileUpdateForm(request.POST, user=user)
        if form.is_valid():
            user.email = form.cleaned_data["email"]
            user.save(update_fields=["email"])
            if profile:
                profile.phone = form.cleaned_data["phone"].strip()
                if profile.is_sommelier:
                    profile.winery_name = form.cleaned_data["winery_name"].strip()
                else:
                    profile.is_subscribed = bool(form.cleaned_data.get("is_subscribed"))
                profile.save()
            messages.success(request, "Дані профілю успішно оновлено!")
            return redirect("profile")

        messages.error(request, "Не вдалося зберегти зміни. Перевірте коректність полів.")
        context = self.get_context_data(profile_form=form, edit_mode=True)
        return self.render_to_response(context)


def _sync_appeals_on_reinstate(sommelier_user: User) -> None:
    """
    При відновленні ліцензії сомельє автоматично переводить його відкриті
    та раніше відхилені апеляції у статус RESOLVED, щоб виключити суперечність
    між активною ліцензією та фільтром «Відхилено».
    """
    now_utc = datetime.now(timezone.utc)
    reinstated_note = "Ліцензію сомельє відновлено Головним Сомельє."
    appeals = ChiefInquiry.objects.filter(
        sommelier=sommelier_user,
        status__in=[
            InquiryStatus.PENDING,
            InquiryStatus.UNDER_REVIEW,
            InquiryStatus.REJECTED,
        ],
    )
    for appeal in appeals:
        appeal.status = InquiryStatus.RESOLVED
        appeal.resolved_at = now_utc
        appeal.is_read_by_sommelier = False
        if not appeal.maitre_response.strip():
            appeal.maitre_response = reinstated_note
        elif reinstated_note not in appeal.maitre_response:
            appeal.maitre_response = f"{appeal.maitre_response}\n\n{reinstated_note}"
        appeal.save(
            update_fields=[
                "status",
                "resolved_at",
                "is_read_by_sommelier",
                "maitre_response",
            ]
        )


# ==============================================================================
# ІТЕРАЦІЯ 5: АПЕЛЯЦІЇ ДО МЕТРА (ChiefInquiry) ТА МОДЕРАЦІЯ СОМЕЛЬЄ
# ==============================================================================


class ChiefInquiryCreateView(LoginRequiredMixin, CreateView):
    """Подання апеляції сомельє до Головного Сомельє (Метра)"""

    model = ChiefInquiry
    form_class = ChiefInquiryForm
    template_name = "accounts/inquiry_form.html"
    success_url = reverse_lazy("profile")

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        profile = getattr(request.user, "profile", None)
        if not profile or not profile.is_sommelier:
            messages.error(request, "Апеляції до Метра можуть подавати виключно сомельє.")
            return redirect("profile")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form: BaseModelForm[ChiefInquiry]) -> HttpResponse:
        form.instance.sommelier = cast(User, self.request.user)
        inquiry = form.instance
        response = super().form_valid(form)
        notify_maitre_new_inquiry(inquiry)
        messages.success(
            self.request,
            "Вашу апеляцію передано на особистий розгляд Головного Сомельє. "
            "Очікуйте резолюцію в особистому кабінеті.",
        )
        return response


class ChiefInquiryDetailView(LoginRequiredMixin, DetailView):
    """Перегляд деталей та резолюції апеляції"""

    model = ChiefInquiry
    template_name = "accounts/inquiry_detail.html"
    context_object_name = "inquiry"

    def get_queryset(self) -> QuerySet[ChiefInquiry]:
        user = self.request.user
        profile = getattr(user, "profile", None)
        is_super = bool(getattr(user, "is_superuser", False))
        # Метр або Адмін бачить усі апеляції, сомельє — лише власні
        if is_super or (profile and profile.is_chief_sommelier):
            return ChiefInquiry.objects.all().select_related("sommelier")
        return ChiefInquiry.objects.filter(sommelier=user)

    def get_object(self, queryset: QuerySet[ChiefInquiry] | None = None) -> ChiefInquiry:
        obj = cast(ChiefInquiry, super().get_object(queryset))
        if (
            obj.sommelier == self.request.user
            and obj.status in (InquiryStatus.RESOLVED, InquiryStatus.REJECTED)
            and not obj.is_read_by_sommelier
        ):
            obj.is_read_by_sommelier = True
            obj.save(update_fields=["is_read_by_sommelier"])
        return obj


class MaitreModerationDashboardView(LoginRequiredMixin, ListView):
    """Кабінет модератора для Головного Сомельє (Ітерація 5.4)"""

    model = ChiefInquiry
    template_name = "accounts/maitre_dashboard.html"
    context_object_name = "inquiries"
    paginate_by = 10

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        profile = getattr(request.user, "profile", None)
        is_super = bool(getattr(request.user, "is_superuser", False))
        if not is_super and not (profile and profile.is_chief_sommelier):
            messages.error(request, "Кабінет модератора доступний виключно для Головного Сомельє.")
            return redirect("profile")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[ChiefInquiry]:
        qs = ChiefInquiry.objects.select_related("sommelier").order_by("-created_at")
        status_filter = self.request.GET.get("status", "").strip()
        if status_filter == "history":
            return qs.filter(status__in=[InquiryStatus.RESOLVED, InquiryStatus.REJECTED])
        if status_filter == InquiryStatus.RESOLVED:
            return qs.filter(status=InquiryStatus.RESOLVED)
        if status_filter == InquiryStatus.REJECTED:
            return qs.filter(status=InquiryStatus.REJECTED)
        if status_filter == InquiryStatus.PENDING:
            return qs.filter(status=InquiryStatus.PENDING)
        # За замовчуванням («Активні»): лише відкриті апеляції без історії
        return qs.filter(status__in=[InquiryStatus.PENDING, InquiryStatus.UNDER_REVIEW])

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["suspended_sommeliers"] = SommelierProfile.objects.filter(
            is_suspended=True
        ).select_related("user")
        context["current_status"] = self.request.GET.get("status", "").strip()
        context["active_appeals_count"] = ChiefInquiry.objects.filter(
            status__in=[InquiryStatus.PENDING, InquiryStatus.UNDER_REVIEW]
        ).count()
        context["resolved_appeals_count"] = ChiefInquiry.objects.filter(
            status=InquiryStatus.RESOLVED
        ).count()
        context["rejected_appeals_count"] = ChiefInquiry.objects.filter(
            status=InquiryStatus.REJECTED
        ).count()
        context["history_appeals_count"] = ChiefInquiry.objects.filter(
            status__in=[InquiryStatus.RESOLVED, InquiryStatus.REJECTED]
        ).count()
        context["resolution_form"] = MaitreResolutionForm()
        return context


class MaitreInquiryResolutionView(LoginRequiredMixin, View):
    """Розгляд апеляції Метром: резолюція та розблокування в 1 клік"""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        user = request.user
        profile = getattr(user, "profile", None)
        is_super = bool(getattr(user, "is_superuser", False))
        if not is_super and not (profile and profile.is_chief_sommelier):
            messages.error(request, "Дія доступна виключно для Головного Сомельє.")
            return redirect("profile")

        inquiry = get_object_or_404(
            ChiefInquiry.objects.select_related("sommelier", "sommelier__profile"),
            pk=pk,
            status=InquiryStatus.PENDING,
        )

        if inquiry.sommelier == user:
            messages.error(request, "Метр не може розглядати власну апеляцію.")
            return redirect("maitre-dashboard")

        if not inquiry.sommelier.is_active:
            messages.error(request, "Неможливо розглянути апеляцію деактивованого акаунта.")
            return redirect("maitre-dashboard")

        form = MaitreResolutionForm(request.POST)

        if form.is_valid():
            resolution = form.cleaned_data["resolution"]
            response_text = form.cleaned_data["maitre_response"]
            now_utc = datetime.now(timezone.utc)

            inquiry.maitre_response = response_text
            inquiry.resolved_at = now_utc
            inquiry.is_read_by_sommelier = False

            somm_profile = getattr(inquiry.sommelier, "profile", None)

            if resolution == "resolve":
                inquiry.status = InquiryStatus.RESOLVED
                inquiry.save()
                if somm_profile and somm_profile.is_suspended:
                    somm_profile.is_suspended = False
                    somm_profile.suspension_reason = ""
                    somm_profile.save()
                _sync_appeals_on_reinstate(inquiry.sommelier)
                messages.success(
                    request,
                    f"Апеляцію #{inquiry.pk} задоволено! "
                    f"Ліцензію сомельє {inquiry.sommelier.username} відновлено.",
                )
            else:
                inquiry.status = InquiryStatus.REJECTED
                inquiry.save()
                messages.warning(
                    request,
                    f"Апеляцію #{inquiry.pk} відхилено. Ліцензія залишається замороженою.",
                )

            notify_sommelier_inquiry_resolution(inquiry)

        return redirect("maitre-dashboard")


class MaitreReinstateSommelierView(LoginRequiredMixin, View):
    """Швидке відновлення ліцензії сомельє в один клік (Ітерація 5.4)"""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        user = request.user
        profile = getattr(user, "profile", None)
        is_super = bool(getattr(user, "is_superuser", False))
        if not is_super and not (profile and profile.is_chief_sommelier):
            messages.error(request, "Дія доступна виключно для Головного Сомельє.")
            return redirect("profile")

        somm_profile = get_object_or_404(
            SommelierProfile.objects.select_related("user"),
            pk=pk,
            role=Role.SOMMELIER,
            is_suspended=True,
        )

        if (
            somm_profile.user == user
            or somm_profile.user.is_superuser
            or somm_profile.is_chief_sommelier
        ):
            messages.error(
                request,
                "Адміністратор або Метр не може змінювати статус власного або вищого профілю.",
            )
            return redirect("maitre-dashboard")

        somm_profile.is_suspended = False
        somm_profile.suspension_reason = ""
        somm_profile.save(update_fields=["is_suspended", "suspension_reason"])
        _sync_appeals_on_reinstate(somm_profile.user)

        messages.success(
            request,
            f"Ліцензію сомельє {somm_profile.user.username} успішно відновлено в один клік!",
        )
        return redirect("maitre-dashboard")


class MaitreToggleSommelierSuspensionView(LoginRequiredMixin, View):
    """Швидке блокування або відновлення ліцензії сомельє Куратором в один клік"""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        user = request.user
        profile = getattr(user, "profile", None)
        is_super = bool(getattr(user, "is_superuser", False))
        if not is_super and not (profile and profile.is_chief_sommelier):
            messages.error(request, "Дія доступна виключно для Головного Сомельє / Куратора.")
            return redirect("profile")

        somm_profile = get_object_or_404(
            SommelierProfile.objects.select_related("user"),
            pk=pk,
            role=Role.SOMMELIER,
        )
        next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")

        if (
            somm_profile.user == user
            or somm_profile.user.is_superuser
            or somm_profile.is_chief_sommelier
        ):
            messages.error(
                request,
                "Адміністратор або Метр не може заблокувати власний обліковий запис.",
            )
            return redirect(next_url or "cellar-overview")

        somm_profile.is_suspended = not somm_profile.is_suspended
        if somm_profile.is_suspended:
            somm_profile.suspension_reason = "Призупинено Куратором у Зведеному Реєстрі вин"
            messages.warning(
                request,
                f"Ліцензію сомельє {somm_profile.user.username} заморожено "
                "(заблоковано створення/редагування вин).",
            )
        else:
            somm_profile.suspension_reason = ""
            messages.success(
                request,
                f"Ліцензію сомельє {somm_profile.user.username} повністю відновлено.",
            )
        somm_profile.save(update_fields=["is_suspended", "suspension_reason"])
        if not somm_profile.is_suspended:
            _sync_appeals_on_reinstate(somm_profile.user)

        next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
        if next_url:
            return redirect(next_url)
        return redirect("cellar-overview")



class DeleteAccountView(LoginRequiredMixin, View):
    """
    GDPR-сумісне безпечне видалення (анонімізація) облікового запису користувачем.
    Деактивує вхід, стирає персональні дані, але зберігає фінансову історію магазину.
    """

    template_name = "accounts/delete_confirm.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        if (
            not isinstance(request.user, User)
            or request.user.is_superuser
            or request.user.is_staff
        ):
            messages.error(request, "Акаунти адміністраторів не підлягають самовидаленню.")
            return redirect("profile")
        return render(request, self.template_name)

    def post(self, request: HttpRequest) -> HttpResponse:
        if (
            not isinstance(request.user, User)
            or request.user.is_superuser
            or request.user.is_staff
        ):
            messages.error(request, "Акаунти адміністраторів не підлягають самовидаленню.")
            return redirect("profile")
        user: User = request.user
        random_suffix = uuid.uuid4().hex[:8]

        # Анонімізація даних згідно з GDPR
        user.username = f"deleted_user_{random_suffix}"
        user.email = f"anonymized_{random_suffix}@vault.local"
        user.first_name = ""
        user.last_name = ""
        user.is_active = False
        user.set_unusable_password()
        user.save()

        # Очищення профілю
        profile = getattr(user, "profile", None)
        if profile:
            profile.phone = ""
            profile.is_subscribed = False
            profile.winery_name = ""
            profile.bio = ""
            profile.save()

        # Завершення сесії
        logout(request)
        messages.info(
            request,
            "Ваш акаунт було деактивовано, а персональні дані успішно видалено.",
        )
        return redirect("index")
