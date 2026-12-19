from datetime import datetime, timezone

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils.html import format_html, format_html_join

from .models import (
    ChiefInquiry,
    DeletedUser,
    InquiryStatus,
    Role,
    SommelierProfile,
    SystemErrorLog,
)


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
        "make_tech_admin",
        "suspend_sommelier",
        "reinstate_sommelier",
    ]

    @admin.action(description="Призначити обраних користувачів Технічним адміністратором")
    def make_tech_admin(
        self,
        request: HttpRequest,
        queryset: QuerySet[SommelierProfile],
    ) -> None:
        count = 0
        for profile in queryset:
            profile.role = Role.TECH_ADMIN
            profile.save()
            user = profile.user
            if not user.is_staff:
                user.is_staff = True
                user.save(update_fields=["is_staff"])
            count += 1
        self.message_user(
            request,
            f"Успішно призначено {count} користувачів Технічним адміністратором.",
            messages.SUCCESS,
        )

    @admin.action(description="Надати обраним користувачам статус Сомельє / Винороба")
    def make_sommelier(
        self,
        request: HttpRequest,
        queryset: QuerySet[SommelierProfile],
    ) -> None:
        updated_count = queryset.update(role=Role.SOMMELIER)
        self.message_user(
            request,
            f"Успішно надано статус Сомельє для {updated_count} користувачів.",
            messages.SUCCESS,
        )

    @admin.action(description="Призначити обраного сомельє Головним сомельє (Метром)")
    def make_chief_sommelier(
        self,
        request: HttpRequest,
        queryset: QuerySet[SommelierProfile],
    ) -> None:
        updated_count = queryset.update(role=Role.CHIEF_SOMMELIER)
        self.message_user(
            request,
            f"Успішно призначено {updated_count} користувачів Головним сомельє (Метром).",
            messages.SUCCESS,
        )

    @admin.action(description="Тимчасово призупинити ліцензію сомельє (блокування)")
    def suspend_sommelier(
        self,
        request: HttpRequest,
        queryset: QuerySet[SommelierProfile],
    ) -> None:
        # Безпека: забороняємо блокувати поточного адміністратора та інших суперюзерів
        protected_ids = [request.user.pk]
        super_ids = User.objects.filter(is_superuser=True).values_list("pk", flat=True)
        protected_ids.extend(super_ids)
        target_qs = queryset.exclude(user_id__in=protected_ids)

        if not target_qs.exists():
            self.message_user(
                request,
                "Адміністратор або Метр не може заблокувати власний акаунт чи суперкористувачів.",
                messages.WARNING,
            )
            return

        now_utc = datetime.now(timezone.utc)
        updated_count = target_qs.update(
            is_suspended=True,
            suspension_reason="Призупинено адміністрацією за порушення правил клубу.",
            tokens_valid_from=now_utc,
        )
        self.message_user(
            request,
            f"Ліцензію {updated_count} сомельє призупинено. Активні сесії відкликано.",
            messages.WARNING,
        )

    @admin.action(description="Відновити дію ліцензії сомельє (розблокування)")
    def reinstate_sommelier(
        self,
        request: HttpRequest,
        queryset: QuerySet[SommelierProfile],
    ) -> None:
        user_ids = list(queryset.values_list("user_id", flat=True))
        updated_count = queryset.update(
            is_suspended=False,
            suspension_reason="",
        )
        now_utc = datetime.now(timezone.utc)
        ChiefInquiry.objects.filter(
            sommelier_id__in=user_ids,
            status__in=[
                InquiryStatus.PENDING,
                InquiryStatus.UNDER_REVIEW,
                InquiryStatus.REJECTED,
            ],
        ).update(
            status=InquiryStatus.RESOLVED,
            resolved_at=now_utc,
            is_read_by_sommelier=False,
        )
        self.message_user(
            request,
            f"Ліцензію {updated_count} сомельє успішно відновлено.",
            messages.SUCCESS,
        )


# Перереєстровуємо UserAdmin з інформативними колонками, бейджами та інлайном
admin.site.unregister(User)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [SommelierProfileInline]

    class Media:
        css = {"all": ("css/admin_vault.css",)}

    def get_inlines(
        self,
        request: HttpRequest,
        obj: User | None = None,
    ) -> list[type[admin.StackedInline]]:
        """На формі створення нового User профіль створюється сигналом, тому інлайн ховаємо"""
        if obj is None:
            return []
        return [SommelierProfileInline]
    list_display = (
        "username",
        "email",
        "club_role_badge",
        "license_status_badge",
        "user_groups_display",
        "is_staff",
        "date_joined",
    )
    list_filter = (
        "profile__role",
        "profile__is_suspended",
        "is_staff",
        "is_superuser",
        "is_active",
        "groups",
    )
    search_fields = (
        "username",
        "email",
        "first_name",
        "last_name",
        "profile__winery_name",
    )

    @admin.display(description="Роль у клубі")
    def club_role_badge(self, obj: User) -> str:
        profile = getattr(obj, "profile", None)
        if obj.is_superuser or (profile and profile.is_chief_sommelier):
            return format_html(
                '<span class="admin-badge admin-badge--maitre">{}</span>',
                "Метр льоху",
            )
        if profile and profile.role == Role.TECH_ADMIN:
            return format_html(
                '<span class="admin-badge admin-badge--tech">{}</span>',
                "Технічний адмін",
            )
        if profile and profile.is_sommelier:
            return format_html(
                '<span class="admin-badge admin-badge--sommelier">{}</span>',
                "Сомельє",
            )
        return format_html(
            '<span class="admin-badge admin-badge--buyer">{}</span>',
            "Покупець",
        )

    @admin.display(description="Статус ліцензії")
    def license_status_badge(self, obj: User) -> str:
        profile = getattr(obj, "profile", None)
        if not profile:
            return format_html('<span class="admin-badge admin-badge--muted">{}</span>', "—")
        if profile.is_suspended:
            return format_html(
                '<span class="admin-badge admin-badge--suspended">{}</span>',
                "Заблоковано",
            )
        return format_html(
            '<span class="admin-badge admin-badge--active">{}</span>',
            "Активна",
        )

    @admin.display(description="Групи доступу")
    def user_groups_display(self, obj: User) -> str:
        groups = [g.name for g in obj.groups.all()]
        if not groups:
            return format_html(
                '<span class="admin-badge admin-badge--muted">{}</span>',
                "Без групи",
            )
        return format_html_join(
            "",
            '<span class="admin-group-tag">{}</span>',
            ((g,) for g in groups),
        )

    def get_queryset(self, request: HttpRequest) -> QuerySet[User]:
        """Активні користувачі з оптимізацією N+1 (select_related + prefetch_related)."""
        return (
            super()
            .get_queryset(request)
            .filter(is_active=True)
            .select_related("profile")
            .prefetch_related("groups")
        )


@admin.register(DeletedUser)
class DeletedUserAdmin(admin.ModelAdmin):
    """Архів GDPR-видалених облікових записів (відокремлено від активних користувачів)"""

    class Media:
        css = {"all": ("css/admin_vault.css",)}

    list_display = (
        "username",
        "email",
        "date_joined",
        "last_login",
        "gdpr_status_badge",
    )
    search_fields = ("username", "email")
    readonly_fields = ("username", "email", "date_joined", "last_login", "is_active")

    def get_queryset(self, request: HttpRequest) -> QuerySet[User]:
        return super().get_queryset(request).filter(is_active=False)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: object | None = None) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: object | None = None) -> bool:
        return False

    @admin.display(description="Статус акаунту")
    def gdpr_status_badge(self, obj: User) -> str:
        return format_html(
            '<span class="admin-badge admin-badge--suspended">{}</span>',
            "GDPR видалено",
        )


@admin.register(SystemErrorLog)
class SystemErrorLogAdmin(admin.ModelAdmin):
    """Журнал системних помилок та падінь для Технічного адміністратора"""

    list_display = ("created_at", "level", "source", "path", "user", "is_resolved")
    list_filter = ("level", "is_resolved", "source", "created_at")
    list_editable = ("is_resolved",)
    search_fields = ("source", "path", "message", "traceback_text")
    readonly_fields = ("level", "source", "path", "user", "message", "traceback_text", "created_at")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False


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

    @admin.action(description="Задовольнити апеляцію та розблокувати сомельє")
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
            profile = getattr(inquiry.sommelier, "profile", None)
            if profile and profile.is_suspended:
                profile.is_suspended = False
                profile.suspension_reason = ""
                profile.save()
        self.message_user(
            request,
            f"Оброблено {queryset.count()} апеляцій: сомельє розблоковано.",
            messages.SUCCESS,
        )

    @admin.action(description="Відхилити апеляцію")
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

