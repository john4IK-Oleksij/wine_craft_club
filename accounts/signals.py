import logging
from typing import Any

from django.contrib.auth.models import Group, Permission, User
from django.contrib.auth.signals import user_logged_in
from django.contrib.contenttypes.models import ContentType
from django.db.models.signals import m2m_changed, post_migrate, post_save
from django.dispatch import receiver

from .models import Role, SommelierProfile

logger = logging.getLogger("django.security")

GROUP_MAITRE = "Метр льоху"
GROUP_SOMMELIER = "Сомельє"
GROUP_CLUB_MEMBER = "Член винного клубу"
GROUP_TECH_ADMIN = "Технічний Адміністратор"
ALL_VAULT_GROUPS = (GROUP_MAITRE, GROUP_SOMMELIER, GROUP_CLUB_MEMBER)


def _ensure_groups_and_permissions() -> dict[str, Group]:
    """Створює або отримує 3 системні групи з відповідними правами доступу"""
    maitre_group, _ = Group.objects.get_or_create(name=GROUP_MAITRE)
    sommelier_group, _ = Group.objects.get_or_create(name=GROUP_SOMMELIER)
    club_group, _ = Group.objects.get_or_create(name=GROUP_CLUB_MEMBER)
    tech_admin_group, _ = Group.objects.get_or_create(name=GROUP_TECH_ADMIN)

    try:
        wine_ct = ContentType.objects.get(app_label="wines", model="wine")
        view_all = Permission.objects.filter(
            content_type=wine_ct, codename="view_all_wines"
        ).first()
        wine_crud = Permission.objects.filter(
            content_type=wine_ct,
            codename__in=["add_wine", "change_wine", "delete_wine", "view_wine"],
        )

        if view_all:
            maitre_group.permissions.add(view_all)
        for perm in wine_crud:
            maitre_group.permissions.add(perm)
            sommelier_group.permissions.add(perm)

        # Права Технічного Адміністратора
        tech_codenames = [
            "view_blacklistedtoken",
            "add_blacklistedtoken",
            "delete_blacklistedtoken",
            "view_outstandingtoken",
            "delete_outstandingtoken",
            "view_logentry",
            "view_session",
            "delete_session",
            "view_user",
            "change_user",
            "view_sommelierprofile",
            "change_sommelierprofile",
            "view_deleteduser",
            "view_group",
            "view_chiefinquiry",
            "change_chiefinquiry",
            "view_winequestion",
            "change_winequestion",
            "view_wine",
            "view_winestory",
            "view_order",
            "view_orderitem",
            "view_systemerrorlog",
            "change_systemerrorlog",
            "delete_systemerrorlog",
        ]
        tech_perms = Permission.objects.filter(codename__in=tech_codenames)
        tech_admin_group.permissions.set(tech_perms)
    except Exception as exc:
        logger.warning("Не вдалося синхронізувати системні групи RBAC: %s", exc)

    return {
        GROUP_MAITRE: maitre_group,
        GROUP_SOMMELIER: sommelier_group,
        GROUP_CLUB_MEMBER: club_group,
        GROUP_TECH_ADMIN: tech_admin_group,
    }


def sync_user_vault_group(user: User, role: str) -> None:
    """Синхронізує членство користувача в одній із системних груп згідно з роллю"""
    groups_dict = _ensure_groups_and_permissions()

    if user.is_superuser or role in (Role.CHIEF_SOMMELIER, Role.ADMIN):
        target_group = groups_dict[GROUP_MAITRE]
    elif role == Role.TECH_ADMIN:
        target_group = groups_dict[GROUP_TECH_ADMIN]
        if not user.is_staff:
            user.is_staff = True
            user.save(update_fields=["is_staff"])
    elif role == Role.SOMMELIER:
        target_group = groups_dict[GROUP_SOMMELIER]
    else:
        target_group = groups_dict[GROUP_CLUB_MEMBER]

    other_groups = [g for name, g in groups_dict.items() if g != target_group]
    user.groups.remove(*other_groups)
    user.groups.add(target_group)


@receiver(post_save, sender=User)
def create_or_update_user_profile(
    sender: type[User],
    instance: User,
    **kwargs: Any,
) -> None:
    """Створює або перевіряє наявність профілю користувача та синхронізує групу"""
    role = (
        Role.ADMIN
        if instance.is_superuser
        else Role.SOMMELIER
        if instance.is_staff
        else Role.BUYER
    )
    profile, _ = SommelierProfile.objects.get_or_create(user=instance, defaults={"role": role})
    sync_user_vault_group(instance, profile.role)


@receiver(post_save, sender=SommelierProfile)
def sync_group_on_profile_change(
    sender: type[SommelierProfile],
    instance: SommelierProfile,
    **kwargs: Any,
) -> None:
    """Синхронізує групу при зміні ролі у SommelierProfile"""
    if instance.role == Role.TECH_ADMIN and not instance.user.is_staff:
        instance.user.is_staff = True
        instance.user.save(update_fields=["is_staff"])
    sync_user_vault_group(instance.user, instance.role)


@receiver(m2m_changed, sender=User.groups.through)
def on_user_groups_changed(
    sender: Any,
    instance: User,
    action: str,
    **kwargs: Any,
) -> None:
    """Синхронізує роль у профілі при призначенні груп у стандартній адмінці користувачів"""
    if action == "post_add":
        if instance.groups.filter(name=GROUP_TECH_ADMIN).exists():
            profile = getattr(instance, "profile", None)
            if profile and profile.role != Role.TECH_ADMIN:
                profile.role = Role.TECH_ADMIN
                profile.save(update_fields=["role"])
            if not instance.is_staff:
                instance.is_staff = True
                instance.save(update_fields=["is_staff"])


@receiver(user_logged_in)
def ensure_profile_on_login(
    sender: type[Any],
    request: Any,
    user: User,
    **kwargs: Any,
) -> None:
    """Гарантує, що при вході у користувача є профіль та актуальна група"""
    role = Role.ADMIN if user.is_superuser else Role.SOMMELIER if user.is_staff else Role.BUYER
    profile, _ = SommelierProfile.objects.get_or_create(user=user, defaults={"role": role})
    sync_user_vault_group(user, profile.role)


@receiver(post_migrate)
def sync_profiles_for_existing_users(sender: Any, **kwargs: Any) -> None:
    """Створює відсутні профілі та групи для користувачів при міграціях"""
    if getattr(sender, "name", None) == "accounts":
        _ensure_groups_and_permissions()
        for user in User.objects.all():
            role = (
                Role.ADMIN
                if user.is_superuser
                else Role.SOMMELIER
                if user.is_staff
                else Role.BUYER
            )
            profile, _ = SommelierProfile.objects.get_or_create(user=user, defaults={"role": role})
            sync_user_vault_group(user, profile.role)
