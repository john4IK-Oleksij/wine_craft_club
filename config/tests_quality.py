from __future__ import annotations

import re
from pathlib import Path

from django.conf import settings
from django.contrib.admin.sites import AdminSite
from django.contrib.auth.models import Group, User
from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.admin import UserAdmin
from accounts.models import Role, SystemErrorLog
from wines.context_processors import notifications_context


class CodeQualityAndSecurityGuardTests(TestCase):
    """Автоматичні регресійні тести чистоти верстки, XSS, верифікації сомельє та логів помилок"""

    def test_no_inline_styles_in_non_email_templates(self) -> None:
        """Жодного inline style= у шаблонах сайту (крім templates/emails/ для Gmail)"""
        templates_dir = Path(settings.BASE_DIR) / "templates"
        offenders: list[str] = []
        for html_file in templates_dir.rglob("*.html"):
            if "emails" in html_file.parts:
                continue
            content = html_file.read_text(encoding="utf-8")
            if re.search(r'\bstyle\s*=\s*["\']', content):
                offenders.append(str(html_file.relative_to(settings.BASE_DIR)))
        self.assertEqual(offenders, [], f"Знайдено inline style= у шаблонах: {offenders}")

    def test_no_inline_styles_in_admin_python(self) -> None:
        """Жодного inline style= у файлах admin.py (використовуємо CSS-класи)"""
        base = Path(settings.BASE_DIR)
        offenders: list[str] = []
        for rel in ("accounts/admin.py", "wines/admin.py", "orders/admin.py"):
            content = (base / rel).read_text(encoding="utf-8")
            if 'style="' in content or "style='" in content:
                offenders.append(rel)
        self.assertEqual(offenders, [], f"Знайдено inline style= в адмінці: {offenders}")

    def test_no_important_in_scss_and_css(self) -> None:
        """Нуль !important у вихідниках SCSS та скомпільованому CSS"""
        base = Path(settings.BASE_DIR)
        offenders: list[str] = []
        for rel in ("src/scss/vault.scss", "static/css/vault.css", "static/css/admin_vault.css"):
            path = base / rel
            if not path.exists():
                continue
            for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                stripped = line.strip()
                if stripped.startswith("//") or stripped.startswith("/*"):
                    continue
                if "!important" in line:
                    offenders.append(f"{rel}:{idx}")
        self.assertEqual(offenders, [], f"Знайдено !important у стилях: {offenders}")

    def test_no_stored_xss_in_admin_group_badge(self) -> None:
        """Назва групи з HTML/JS обов'язково екранується через format_html_join (захист від XSS)"""
        user = User.objects.create_user(username="xss_probe", password="StrongPassword123!")
        evil_group = Group.objects.create(name='<script>alert("xss")</script>')
        user.groups.add(evil_group)

        user_admin = UserAdmin(User, AdminSite())
        rendered = user_admin.user_groups_display(user)
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)

    def test_sommelier_signup_requires_maitre_verification_and_notifies_maitre(self) -> None:
        """Новий сомельє після реєстрації очікує верифікації Метра і збільшує бейдж Модерації"""
        maitre = User.objects.create_user(username="maitre_chief", password="StrongPassword123!")
        maitre.profile.role = Role.CHIEF_SOMMELIER
        maitre.profile.save()

        resp = self.client.post(
            reverse("signup"),
            {
                "username": "new_somm_verify",
                "email": "new_somm@winery.ua",
                "password1": "StrongPassword123!",
                "password2": "StrongPassword123!",
                "account_type": Role.SOMMELIER,
                "winery_name": "Chateau Verify",
            },
        )
        self.assertRedirects(resp, reverse("profile"))

        new_user = User.objects.get(username="new_somm_verify")
        self.assertTrue(new_user.profile.is_suspended)
        self.assertEqual(new_user.profile.suspension_reason, "Очікує верифікації Метра")

        factory = RequestFactory()
        req = factory.get("/")
        req.user = maitre
        ctx = notifications_context(req)
        self.assertGreaterEqual(ctx["maitre_moderation_count"], 1)

    def test_unified_error_pages_and_system_error_log(self) -> None:
        """Універсальна сторінка errors.html коректно рендерить 400/403/404/500 і пише 500 у БД"""
        for code in (400, 403, 404):
            resp = self.client.get(f"/preview/{code}/")
            self.assertEqual(resp.status_code, code)
            self.assertContains(resp, str(code), status_code=code)

        before_count = SystemErrorLog.objects.count()
        resp_500 = self.client.get("/preview/500/")
        self.assertEqual(resp_500.status_code, 500)
        self.assertEqual(SystemErrorLog.objects.count(), before_count + 1)
