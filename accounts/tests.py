from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Role


class AccountsTests(TestCase):
    """Тести авторизації, реєстрації та системи ролей RBAC"""

    def test_signup_page_status(self) -> None:
        response = self.client.get(reverse("signup"))
        self.assertEqual(response.status_code, 200)

    def test_user_profile_auto_creation_signal(self) -> None:
        """Перевірка автоматичного створення SommelierProfile через сигнал"""
        user = User.objects.create_user(
            username="new_buyer",
            password="testpassword123",
        )
        self.assertTrue(hasattr(user, "profile"))
        self.assertEqual(user.profile.role, Role.BUYER)
        self.assertFalse(user.profile.is_suspended)
        self.assertFalse(user.profile.is_sommelier)
        self.assertFalse(user.profile.is_chief_sommelier)
        self.assertFalse(user.profile.is_subscribed)
        self.assertEqual(user.profile.phone, "")

    def test_buyer_signup_success(self) -> None:
        """Перевірка успішної реєстрації нового покупця за замовчуванням"""
        response = self.client.post(
            reverse("signup"),
            {
                "account_type": Role.BUYER,
                "username": "wine_connoisseur",
                "email": "connoisseur@test.com",
                "is_subscribed": True,
                "password1": "ComplexPassword2026!",
                "password2": "ComplexPassword2026!",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        user = User.objects.get(username="wine_connoisseur")
        self.assertEqual(user.email, "connoisseur@test.com")
        self.assertTrue(user.profile.is_subscribed)
        self.assertEqual(user.profile.role, Role.BUYER)
        self.assertFalse(user.profile.is_sommelier)

    def test_sommelier_signup_with_winery(self) -> None:
        """Перевірка успішної реєстрації винороба з назвою виноробні"""
        response = self.client.post(
            reverse("signup"),
            {
                "account_type": Role.SOMMELIER,
                "username": "chateau_master",
                "email": "master@chateau.com",
                "winery_name": "Château Margaux",
                "password1": "ComplexPassword2026!",
                "password2": "ComplexPassword2026!",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        user = User.objects.get(username="chateau_master")
        self.assertEqual(user.profile.role, Role.SOMMELIER)
        self.assertTrue(user.profile.is_sommelier)
        self.assertEqual(user.profile.winery_name, "Château Margaux")
        self.assertFalse(user.profile.is_subscribed)

    def test_sommelier_signup_without_winery_rejected(self) -> None:
        """Перевірка відхилення реєстрації винороба без вказання назви шато"""
        response = self.client.post(
            reverse("signup"),
            {
                "account_type": Role.SOMMELIER,
                "username": "nameless_winemaker",
                "email": "nameless@test.com",
                "winery_name": "",
                "password1": "ComplexPassword2026!",
                "password2": "ComplexPassword2026!",
            },
        )
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertIn("winery_name", form.errors)
        self.assertFalse(User.objects.filter(username="nameless_winemaker").exists())

    def test_signup_duplicate_email_rejected(self) -> None:
        """Перевірка заборони реєстрації з однаковою електронною поштою"""
        User.objects.create_user(
            username="existing_user",
            email="unique@test.com",
            password="testpassword123",
        )
        response = self.client.post(
            reverse("signup"),
            {
                "username": "another_user",
                "email": "unique@test.com",
                "password1": "ComplexPassword2026!",
                "password2": "ComplexPassword2026!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="another_user").exists())

    def test_profile_view_authenticated(self) -> None:
        """Перевірка доступу до сторінки особистого профілю"""
        User.objects.create_user(
            username="profile_tester",
            email="tester@test.com",
            password="testpassword123",
        )
        self.client.login(username="profile_tester", password="testpassword123")
        response = self.client.get(reverse("profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "profile_tester")
        self.assertContains(response, "tester@test.com")

    def test_gdpr_account_deletion_anonymization(self) -> None:
        """Перевірка деактивації та анонімізації даних за стандартом GDPR"""
        user = User.objects.create_user(
            username="delete_me_user",
            email="victim@test.com",
            password="testpassword123",
        )
        user.profile.phone = "+380507776655"
        user.profile.save()

        self.client.login(username="delete_me_user", password="testpassword123")

        # Перехід на сторінку підтвердження
        confirm_resp = self.client.get(reverse("account-delete"))
        self.assertEqual(confirm_resp.status_code, 200)
        self.assertContains(confirm_resp, "Видалення облікового запису")

        # Відправка POST на видалення
        delete_resp = self.client.post(reverse("account-delete"), follow=True)
        self.assertEqual(delete_resp.status_code, 200)

        # Користувач не активний і анонімізований
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertFalse(user.has_usable_password())
        self.assertTrue(user.username.startswith("deleted_user_"))
        self.assertTrue(user.email.startswith("anonymized_"))
        self.assertEqual(user.profile.phone, "")
        self.assertFalse(user.profile.is_subscribed)

    def test_sommelier_role_and_helpers(self) -> None:
        """Перевірка прав сомельє та Метра"""
        sommelier = User.objects.create_user(
            username="craft_sommelier",
            password="testpassword123",
        )
        sommelier.profile.role = Role.SOMMELIER
        sommelier.profile.winery_name = "Château de Test"
        sommelier.profile.save()

        self.assertTrue(sommelier.profile.is_sommelier)
        self.assertTrue(sommelier.profile.is_active_sommelier)
        self.assertFalse(sommelier.profile.is_chief_sommelier)

        # Призначення Метром (Головним сомельє)
        sommelier.profile.role = Role.CHIEF_SOMMELIER
        sommelier.profile.save()
        self.assertTrue(sommelier.profile.is_chief_sommelier)
        self.assertTrue(sommelier.profile.is_sommelier)

    def test_sommelier_suspension_soft_lock(self) -> None:
        """Перевірка м'якого блокування ліцензії сомельє"""
        sommelier = User.objects.create_user(
            username="suspended_sommelier",
            password="testpassword123",
        )
        sommelier.profile.role = Role.SOMMELIER
        sommelier.profile.is_suspended = True
        sommelier.profile.suspension_reason = "Порушення регламенту маркування врожаю"
        sommelier.profile.save()

        self.assertTrue(sommelier.profile.is_sommelier)
        self.assertFalse(sommelier.profile.is_active_sommelier)
        self.assertEqual(
            sommelier.profile.suspension_reason,
            "Порушення регламенту маркування врожаю",
        )
