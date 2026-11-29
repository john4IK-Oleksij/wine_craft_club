from typing import Any
from django.db import migrations


def create_tech_admin_group(apps: Any, schema_editor: Any) -> None:
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")

    group, _ = Group.objects.get_or_create(name="Технічний Адміністратор")

    tech_codenames = [
        # Токени API
        "view_blacklistedtoken",
        "add_blacklistedtoken",
        "delete_blacklistedtoken",
        "view_outstandingtoken",
        "delete_outstandingtoken",
        # Системний лог та сесії
        "view_logentry",
        "view_session",
        "delete_session",
        # Користувачі та профілі
        "view_user",
        "change_user",
        "view_sommelierprofile",
        "change_sommelierprofile",
        "view_deleteduser",
        "view_group",
        # Апеляції та запитання
        "view_chiefinquiry",
        "change_chiefinquiry",
        "view_winequestion",
        "change_winequestion",
        # Перегляд бізнес-об'єктів (Read-Only)
        "view_wine",
        "view_winestory",
        "view_order",
        "view_orderitem",
    ]

    perms = Permission.objects.filter(codename__in=tech_codenames)
    group.permissions.set(perms)


def remove_tech_admin_group(apps: Any, schema_editor: Any) -> None:
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name="Технічний Адміністратор").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_deleteduser"),
        ("token_blacklist", "0012_alter_outstandingtoken_user"),
        ("wines", "0010_alter_wine_image_alter_winestory_cover_image"),
        ("orders", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_tech_admin_group, remove_tech_admin_group),
    ]
