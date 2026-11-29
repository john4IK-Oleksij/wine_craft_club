from django.contrib.auth.models import Group, User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from config.emails import (
    clean_email_subject,
    notify_buyer_question_answered,
    notify_maitre_new_inquiry,
    notify_sommelier_inquiry_resolution,
    notify_sommelier_new_question,
    send_vault_email,
)
from wines.models import Wine, WineQuestion

from .models import ChiefInquiry, InquiryStatus, Role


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


class EmailNotificationTests(TestCase):
    """Тести поштового рушія Gmail SMTP та транзакційних сповіщень (Ітерація 6)"""

    def setUp(self) -> None:
        self.sommelier = User.objects.create_user(
            username="pierre_vigneron",
            email="pierre@winery.fr",
            password="testpassword123",
        )
        self.sommelier.profile.role = Role.SOMMELIER
        self.sommelier.profile.winery_name = "Château de Test"
        self.sommelier.profile.save()

        self.maitre = User.objects.create_superuser(
            username="maitre_alex",
            email="maitre@wine-vault.local",
            password="testpassword123",
        )

        self.wine = Wine.objects.create(
            title="Grand Test Vintage",
            winery="Château de Test",
            region="Bordeaux",
            year=2020,
            wine_type="red",
            grape="Merlot",
            price=1500.00,
            sommelier=self.sommelier,
            is_active=True,
        )

    def test_clean_email_subject_header_injection_protection(self) -> None:
        """Перевірка захисту від CRLF ін'єкцій у заголовку листа"""
        malicious = "Нове замовлення\r\nBcc: hacker@evil.com\nSubject: Spoofed"
        cleaned = clean_email_subject(malicious)
        self.assertNotIn("\r", cleaned)
        self.assertNotIn("\n", cleaned)
        self.assertEqual(cleaned, "Нове замовлення Bcc: hacker@evil.com Subject: Spoofed")

    def test_send_vault_email_rendered_outbox(self) -> None:
        """Перевірка відправки багатокомпонентного HTML листа через outbox"""
        mail.outbox.clear()
        success = send_vault_email(
            subject="Тестове сповіщення WINE VAULT",
            recipient_list=["testuser@domain.com"],
            template_name="emails/base_email.html",
            context={},
        )
        self.assertTrue(success)
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertEqual(sent.subject, "Тестове сповіщення WINE VAULT")
        self.assertIn("testuser@domain.com", sent.to)
        self.assertIn("WINE VAULT", sent.body)

    def test_notify_sommelier_new_question(self) -> None:
        """Перевірка сповіщення сомельє про нове запитання покупця"""
        mail.outbox.clear()
        question = WineQuestion.objects.create(
            wine=self.wine,
            sender_name="Олексій",
            sender_email="buyer@customer.ua",
            question="Яка оптимальна температура подачі для цього вінтажу?",
        )
        with self.captureOnCommitCallbacks(execute=True):
            notify_sommelier_new_question(question)

        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertIn(self.sommelier.email, sent.to)
        self.assertIn("Grand Test Vintage", sent.subject)
        self.assertIn("Олексій", sent.body)

    def test_notify_maitre_new_inquiry(self) -> None:
        """Перевірка сповіщення Метра про нову апеляцію сомельє"""
        mail.outbox.clear()
        inquiry = ChiefInquiry.objects.create(
            sommelier=self.sommelier,
            subject="Апеляція щодо оновлення ліцензії",
            message="Надав усі необхідні сертифікати якості врожаю.",
        )
        with self.captureOnCommitCallbacks(execute=True):
            notify_maitre_new_inquiry(inquiry)

        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertIn(self.maitre.email, sent.to)
        self.assertIn("Апеляція щодо оновлення ліцензії", sent.subject)

    def test_notify_sommelier_inquiry_resolution(self) -> None:
        """Перевірка сповіщення сомельє про винесену резолюцію Метра"""
        mail.outbox.clear()
        inquiry = ChiefInquiry.objects.create(
            sommelier=self.sommelier,
            subject="Апеляція ліцензії",
            message="Прошу розблокувати.",
            status=InquiryStatus.RESOLVED,
            maitre_response="Ліцензію відновлено.",
        )
        with self.captureOnCommitCallbacks(execute=True):
            notify_sommelier_inquiry_resolution(inquiry)

        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertIn(self.sommelier.email, sent.to)
        self.assertIn("Резолюція Головного Сомельє", sent.subject)

    def test_notify_buyer_question_answered(self) -> None:
        """Перевірка сповіщення покупця про відповідь майстра"""
        mail.outbox.clear()
        question = WineQuestion.objects.create(
            wine=self.wine,
            sender_name="Олексій",
            sender_email="buyer@customer.ua",
            question="Чи потрібна декантація?",
            answer="Так, радимо декантувати 30 хвилин перед подачею.",
            is_answered=True,
        )
        with self.captureOnCommitCallbacks(execute=True):
            notify_buyer_question_answered(question)

        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertIn("buyer@customer.ua", sent.to)
        self.assertIn("Відповідь сомельє", sent.subject)
        self.assertIn("декантувати 30 хвилин", sent.body)


class TechAdminRoleTests(TestCase):
    """Тести ролі та групи Технічного Адміністратора"""

    def test_assign_tech_admin_role_syncs_group_and_staff(self) -> None:
        user = User.objects.create_user(
            username="tech_servisant",
            email="tech@service.ua",
            password="testpassword123",
        )
        self.assertFalse(user.is_staff)
        user.profile.role = Role.TECH_ADMIN
        user.profile.save()

        user.refresh_from_db()
        self.assertTrue(user.is_staff)
        self.assertTrue(user.groups.filter(name="Технічний Адміністратор").exists())
        self.assertTrue(user.profile.is_tech_admin)

    def test_assign_tech_admin_group_syncs_profile_role(self) -> None:
        user = User.objects.create_user(
            username="tech_servisant_2",
            email="tech2@service.ua",
            password="testpassword123",
        )
        group, _ = Group.objects.get_or_create(name="Технічний Адміністратор")
        user.groups.add(group)

        user.refresh_from_db()
        user.profile.refresh_from_db()
        self.assertTrue(user.is_staff)
        self.assertEqual(user.profile.role, Role.TECH_ADMIN)


