from typing import Any

from django.contrib.auth.models import User
from django.contrib.auth.signals import user_logged_in
from django.db.models.signals import post_migrate, post_save
from django.dispatch import receiver

from .models import Role, SommelierProfile


@receiver(post_save, sender=User)
def create_or_update_user_profile(
    sender: type[User],
    instance: User,
    **kwargs: Any,
) -> None:
    """Створює або перевіряє наявність профілю користувача"""
    role = (
        Role.ADMIN
        if instance.is_superuser
        else Role.SOMMELIER
        if instance.is_staff
        else Role.BUYER
    )
    SommelierProfile.objects.get_or_create(user=instance, defaults={"role": role})


@receiver(user_logged_in)
def ensure_profile_on_login(
    sender: type[Any],
    request: Any,
    user: User,
    **kwargs: Any,
) -> None:
    """Гарантує, що при вході у користувача завжди є зв'язаний профіль"""
    role = Role.ADMIN if user.is_superuser else Role.SOMMELIER if user.is_staff else Role.BUYER
    SommelierProfile.objects.get_or_create(user=user, defaults={"role": role})


@receiver(post_migrate)
def sync_profiles_for_existing_users(sender: Any, **kwargs: Any) -> None:
    """Створює відсутні профілі для користувачів, створених до міграцій"""
    if getattr(sender, "name", None) == "accounts":
        for user in User.objects.all():
            role = (
                Role.ADMIN
                if user.is_superuser
                else Role.SOMMELIER
                if user.is_staff
                else Role.BUYER
            )
            SommelierProfile.objects.get_or_create(user=user, defaults={"role": role})
