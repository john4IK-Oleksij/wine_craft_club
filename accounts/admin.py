from datetime import datetime, timezone

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from django.db.models import QuerySet
from django.http import HttpRequest

from .models import ChiefInquiry, InquiryStatus, Role, SommelierProfile


class SommelierProfileInline(admin.StackedInline):
    """Вбудований профіль у стандартну форму користувача Django"""

    model = SommelierProfile
    can_delete = False
    verbose_name = "Профіль сомельє / RBAC"
    verbose_name_plural = "Профіль сомельє / RBAC"
    fk_name = "user"


@admin.register(SommelierProfile)
class SommelierProfileAdmin(admin.ModelAdmin):
    """
    Панель керування статусом сомельє, ліцензіями та призначенням Головного Сомельє (Метра).
    """

    list_display = [
        "user",
        "role",
        "is_suspended",
        "winery_name",
        "tokens_valid_from",
        "created_at",
    ]
    list_editable = ["role", "is_suspended"]
    list_filter = ["role", "is_suspended", "created_at"]
    search_fields = ["user__username", "user__email", "winery_name"]
    readonly_fields = ["created_at", "updated_at"]
    actions = [
        "make_sommelier",
        "make_chief_sommelier",
        "suspend_sommelier",
        "reinstate_sommelier",
    ]

    @admin.action(description="🍇 Надати обраним користувачам статус Сомельє / Винороба")
    def make_sommelier(
        self,
        request: HttpRequest,
        queryset: QuerySet[SommelierProfile],
    ) -> None:
        updated_count = queryset.update(role=Role.SOMMELIER)
        self.message_user(
            request,
            f"Успішно надано статус Сомельє для {updated_count} користувачів!",
            messages.SUCCESS,
        )

    @admin.action(description="👑 Призначити обраного сомельє Головним сомельє (Метром)")
    def make_chief_sommelier(
        self,
        request: HttpRequest,
        queryset: QuerySet[SommelierProfile],
    ) -> None:
        updated_count = queryset.update(role=Role.CHIEF_SOMMELIER)
        self.message_user(
            request,
            f"Успішно призначено {updated_count} користувачів Головним сомельє (Метром)!",
            messages.SUCCESS,
        )

    @admin.action(description="🛑 Тимчасово призупинити ліцензію сомельє (блокування)")
    def suspend_sommelier(
        self,
        request: HttpRequest,
        queryset: QuerySet[SommelierProfile],
    ) -> None:
        now_utc = datetime.now(timezone.utc)
        updated_count = queryset.update(
            is_suspended=True,
            suspension_reason="Призупинено адміністрацією за порушення правил клубу.",
            tokens_valid_from=now_utc,
        )
        self.message_user(
            request,
            f"Ліцензію {updated_count} сомельє призупинено. Всі їхні активні JWT-сесії відкликано.",
            messages.WARNING,
        )

    @admin.action(description="✅ Відновити дію ліцензії сомельє (розблокування)")
    def reinstate_sommelier(
        self,
        request: HttpRequest,
        queryset: QuerySet[SommelierProfile],
    ) -> None:
        updated_count = queryset.update(
            is_suspended=False,
            suspension_reason="",
        )
        self.message_user(
            request,
            f"Ліцензію {updated_count} сомельє успішно відновлено!",
            messages.SUCCESS,
        )


# Перереєстровуємо UserAdmin з інлайном профілю
admin.site.unregister(User)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [SommelierProfileInline]


@admin.register(ChiefInquiry)
class ChiefInquiryAdmin(admin.ModelAdmin):
    """Панель розгляду апеляцій сомельє Головним Сомельє та Адміном (Ітерація 5)"""

    list_display = (
        "id",
        "sommelier",
        "subject",
        "status",
        "created_at",
        "resolved_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("sommelier__username", "subject", "message", "maitre_response")
    readonly_fields = ("created_at", "resolved_at")
    list_per_page = 25
    actions = ["resolve_inquiry", "reject_inquiry"]

    @admin.action(description="✅ Задовольнити апеляцію та розблокувати сомельє")
    def resolve_inquiry(
        self,
        request: HttpRequest,
        queryset: QuerySet[ChiefInquiry],
    ) -> None:
        now_utc = datetime.now(timezone.utc)
        for inquiry in queryset:
            inquiry.status = InquiryStatus.RESOLVED
            inquiry.resolved_at = now_utc
            if not inquiry.maitre_response:
                inquiry.maitre_response = "Апеляцію розглянуто та задоволено. Обмеження знято."
            inquiry.save()
            # Автоматично знімаємо блокування з сомельє
            profile = getattr(inquiry.sommelier, "profile", None)
            if profile and profile.is_suspended:
                profile.is_suspended = False
                profile.suspension_reason = ""
                profile.save()
        self.message_user(
            request,
            f"Оброблено {queryset.count()} апеляцій: сомельє розблоковано!",
            messages.SUCCESS,
        )

    @admin.action(description="❌ Відхилити апеляцію")
    def reject_inquiry(
        self,
        request: HttpRequest,
        queryset: QuerySet[ChiefInquiry],
    ) -> None:
        now_utc = datetime.now(timezone.utc)
        queryset.update(
            status=InquiryStatus.REJECTED,
            resolved_at=now_utc,
            maitre_response="Апеляцію відхилено після повторного органолептичного аналізу партії.",
        )
        self.message_user(
            request,
            f"Відхилено {queryset.count()} апеляцій.",
            messages.WARNING,
        )

