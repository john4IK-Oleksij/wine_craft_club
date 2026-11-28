from datetime import datetime, timezone

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from django.db.models import QuerySet
from django.http import HttpRequest

from .models import Role, SommelierProfile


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
    list_filter = ["role", "is_suspended", "created_at"]
    search_fields = ["user__username", "user__email", "winery_name"]
    readonly_fields = ["created_at", "updated_at"]
    actions = ["make_chief_sommelier", "suspend_sommelier", "reinstate_sommelier"]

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
