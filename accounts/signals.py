from typing import Any

from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Role, SommelierProfile


@receiver(post_save, sender=User)
def create_or_update_user_profile(
    sender: type[User],
    instance: User,
    created: bool,
    **kwargs: Any,
) -> None:
    """Автоматично створює профіль при реєстрації нового користувача"""
    if created:
        role = (
            Role.ADMIN
            if instance.is_superuser
            else Role.SOMMELIER
            if instance.is_staff
            else Role.BUYER
        )
        SommelierProfile.objects.get_or_create(user=instance, defaults={"role": role})
