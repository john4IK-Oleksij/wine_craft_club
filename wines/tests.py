from decimal import Decimal

from django.contrib.auth.models import Permission, User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Wine


class WineVaultSecurityTests(TestCase):
    """Тести безпеки, ізоляції володіння та прав доступу (RBAC)"""

    def setUp(self) -> None:
        self.sommelier_a = User.objects.create_user(
            username="sommelier_a",
            password="pass_sommelier_a_123",
        )
        self.sommelier_a.profile.role = "sommelier"
        self.sommelier_a.profile.save()

        self.sommelier_b = User.objects.create_user(
            username="sommelier_b",
            password="pass_sommelier_b_123",
        )
        self.sommelier_b.profile.role = "sommelier"
        self.sommelier_b.profile.save()

        self.curator = User.objects.create_user(
            username="curator_user",
            password="pass_curator_123",
        )
        # Надання права view_all_wines куратору
        perm = Permission.objects.get(codename="view_all_wines")
        self.curator.user_permissions.add(perm)

        # Створення зразків вина
        self.wine_a = Wine.objects.create(
            title="Château Margaux Premier Grand Cru",
            winery="Château Margaux",
            region="Bordeaux, France",
            year=2015,
            wine_type="red",
            grape="Cabernet Sauvignon, Merlot",
            price=Decimal("850.00"),
            rating=98,
            tasting_notes="Глибокий рубіновий колір, ноти ожини, кедру та тютюну.",
            sommelier=self.sommelier_a,
        )
        self.wine_b = Wine.objects.create(
            title="Barolo Monfortino Riserva",
            winery="Giacomo Conterno",
            region="Piedmont, Italy",
            year=2013,
            wine_type="red",
            grape="Nebbiolo",
            price=Decimal("1200.00"),
            rating=99,
            tasting_notes="Складний аромат троянди, смоли, вишні та трюфеля.",
            sommelier=self.sommelier_b,
        )

    def test_marketplace_index_accessible_to_anonymous_guest(self) -> None:
        """Головна вітрина маркетплейсу доступна гостю без авторизації (200 OK)"""
        response = self.client.get(reverse("index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.wine_a.title)
        self.assertContains(response, self.wine_b.title)

    def test_anonymous_cellar_redirects_to_login(self) -> None:
        """Анонімний користувач при переході в особистий льох перенаправляється на логін"""
        response = self.client.get(reverse("wine-list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_sommelier_sees_only_own_wines_in_cellar(self) -> None:
        """Сомельє А бачить у власному льоху (/cellar/) лише свої пляшки"""
        self.client.force_login(self.sommelier_a)
        response = self.client.get(reverse("wine-list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.wine_a.title)
        self.assertNotContains(response, self.wine_b.title)

    def test_public_wine_detail_accessible_to_all(self) -> None:
        """Дегустаційна карта вина доступна для перегляду покупцям і колегам"""
        self.client.force_login(self.sommelier_a)
        response = self.client.get(reverse("wine-detail", kwargs={"pk": self.wine_b.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.wine_b.title)

    def test_ownership_isolation_update_view(self) -> None:
        """Сомельє А не може редагувати пляшку сомельє Б (отримує 404)"""
        self.client.force_login(self.sommelier_a)
        response = self.client.get(reverse("wine-update", kwargs={"pk": self.wine_b.pk}))
        self.assertEqual(response.status_code, 404)

    def test_ownership_isolation_delete_view(self) -> None:
        """Сомельє А не може списати пляшку сомельє Б (отримує 404)"""
        self.client.force_login(self.sommelier_a)
        response = self.client.get(reverse("wine-delete", kwargs={"pk": self.wine_b.pk}))
        self.assertEqual(response.status_code, 404)

    def test_buyer_cannot_access_cellar(self) -> None:
        """Покупець без прав сомельє перенаправляється з /cellar/ до свого профілю"""
        buyer = User.objects.create_user(username="test_buyer_guest", password="testpass123")
        self.client.force_login(buyer)
        response = self.client.get(reverse("wine-list"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("profile"))

    def test_curator_overview_access_denied_without_permission(self) -> None:
        """Звичайний сомельє А без спеціальних прав отримує 403 Forbidden на огляд куратора"""
        self.client.force_login(self.sommelier_a)
        response = self.client.get(reverse("cellar-overview"))
        self.assertEqual(response.status_code, 403)

    def test_curator_overview_access_granted_with_permission(self) -> None:
        """Куратор з правом view_all_wines бачить вина обох сомельє"""
        self.client.force_login(self.curator)
        response = self.client.get(reverse("cellar-overview"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.wine_a.title)
        self.assertContains(response, self.wine_b.title)


class WineStockAndMasterRatingTests(TestCase):
    """Тести складського обліку (stock), оцінки Метра (master_rating) та CheckConstraints"""

    def setUp(self) -> None:
        self.sommelier = User.objects.create_user(
            username="somm_tester",
            password="testpass123",
        )
        self.sommelier.profile.role = "sommelier"
        self.sommelier.profile.save()

    def test_default_stock_and_master_rating_none(self) -> None:
        """Перевірка дефолтних значень: stock=1, master_rating=None, is_in_stock=True"""
        wine = Wine.objects.create(
            title="Vintage Reserve",
            winery="Test Winery",
            region="Bordeaux",
            year=2015,
            wine_type="red",
            grape="Merlot",
            price=Decimal("150.00"),
            rating=92,
            sommelier=self.sommelier,
        )
        self.assertEqual(wine.stock, 1)
        self.assertIsNone(wine.master_rating)
        self.assertTrue(wine.is_in_stock)

    def test_stock_zero_marks_out_of_stock(self) -> None:
        """Вино з залишком 0 має is_in_stock=False"""
        wine = Wine.objects.create(
            title="Sold Out Wine",
            winery="Test Winery",
            region="Bordeaux",
            year=2015,
            wine_type="red",
            grape="Merlot",
            price=Decimal("100.00"),
            stock=0,
            rating=90,
            sommelier=self.sommelier,
        )
        self.assertEqual(wine.stock, 0)
        self.assertFalse(wine.is_in_stock)

    def test_master_rating_assignment(self) -> None:
        """Метр може присвоїти оцінку від 1 до 100"""
        wine = Wine.objects.create(
            title="Grand Rating Wine",
            winery="Test Winery",
            region="Bordeaux",
            year=2015,
            wine_type="red",
            grape="Merlot",
            price=Decimal("250.00"),
            stock=5,
            rating=94,
            master_rating=98,
            sommelier=self.sommelier,
        )
        self.assertEqual(wine.master_rating, 98)

    def test_database_constraint_rejects_negative_price(self) -> None:
        """БД CheckConstraint блокує збереження ціни <= 0"""
        with transaction.atomic(), self.assertRaises(IntegrityError):
            Wine.objects.create(
                title="Negative Price Wine",
                winery="Test Winery",
                region="Bordeaux",
                year=2015,
                wine_type="red",
                grape="Merlot",
                price=Decimal("-10.00"),
                stock=5,
                sommelier=self.sommelier,
            )

    def test_database_constraint_rejects_negative_stock(self) -> None:
        """БД CheckConstraint блокує від'ємний залишок на складі"""
        with transaction.atomic(), self.assertRaises(IntegrityError):
            Wine.objects.create(
                title="Negative Stock Wine",
                winery="Test Winery",
                region="Bordeaux",
                year=2015,
                wine_type="red",
                grape="Merlot",
                price=Decimal("100.00"),
                stock=-1,
                sommelier=self.sommelier,
            )

    def test_database_constraint_rejects_invalid_rating(self) -> None:
        """БД CheckConstraint блокує рейтинг менше 1 або більше 100"""
        with transaction.atomic(), self.assertRaises(IntegrityError):
            Wine.objects.create(
                title="Invalid Rating Wine",
                winery="Test Winery",
                region="Bordeaux",
                year=2015,
                wine_type="red",
                grape="Merlot",
                price=Decimal("100.00"),
                stock=5,
                rating=105,
                sommelier=self.sommelier,
            )

    def test_database_constraint_rejects_invalid_master_rating(self) -> None:
        """БД CheckConstraint блокує оцінку Метра менше 1 або більше 100"""
        with transaction.atomic(), self.assertRaises(IntegrityError):
            Wine.objects.create(
                title="Invalid Master Rating Wine",
                winery="Test Winery",
                region="Bordeaux",
                year=2015,
                wine_type="red",
                grape="Merlot",
                price=Decimal("100.00"),
                stock=5,
                master_rating=0,
                sommelier=self.sommelier,
            )

    def test_wine_detail_template_renders_stock_and_master_rating(self) -> None:
        """Сторінка паспорта вина відображає залишок та оцінку Метра за slug та pk"""
        wine = Wine.objects.create(
            title="Showcase Bottle",
            winery="Showcase Winery",
            region="Tuscany",
            year=2017,
            wine_type="red",
            grape="Sangiovese",
            price=Decimal("180.00"),
            stock=7,
            rating=93,
            master_rating=97,
            sommelier=self.sommelier,
        )
        # Перевірка доступу за SEO slug-url
        response = self.client.get(reverse("wine-detail", kwargs={"slug": wine.slug}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "7 пляшок")
        self.assertContains(response, "97 / 100")

        # Перевірка зворотної сумісності за pk
        response_pk = self.client.get(reverse("wine-detail", kwargs={"pk": wine.pk}))
        self.assertEqual(response_pk.status_code, 200)

    def test_slug_and_public_id_auto_generation(self) -> None:
        """Автоматична генерація public_id та slug формату <title>-<year>-<shortuuid>"""
        wine = Wine.objects.create(
            title="Château Grand Chêne",
            winery="Château Grand Chêne",
            region="Bordeaux",
            year=2016,
            wine_type="red",
            grape="Cabernet Franc",
            price=Decimal("210.00"),
            sommelier=self.sommelier,
        )
        self.assertIsNotNone(wine.public_id)
        self.assertTrue(wine.slug.startswith("chateau-grand-chene-2016-"))
        expected_url = reverse("wine-detail", kwargs={"slug": wine.slug})
        self.assertEqual(wine.get_absolute_url(), expected_url)

    def test_database_constraint_rejects_invalid_year(self) -> None:
        """БД CheckConstraint блокує рік врожаю менше 1900"""
        with transaction.atomic(), self.assertRaises(IntegrityError):
            Wine.objects.create(
                title="Ancient Wine",
                winery="Old Winery",
                region="Rome",
                year=1850,
                wine_type="red",
                grape="Ancient",
                price=Decimal("500.00"),
                sommelier=self.sommelier,
            )

    def test_image_validation_rejects_invalid_extension(self) -> None:
        """Валідатор зображення блокує заборонені розширення (наприклад .exe або .txt)"""
        from django.core.exceptions import ValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile

        from wines.models import _validate_wine_image

        invalid_file = SimpleUploadedFile(
            "malicious.txt",
            b"not an image",
            content_type="text/plain",
        )
        with self.assertRaises(ValidationError):
            _validate_wine_image(invalid_file)

    def test_wine_form_includes_stock(self) -> None:
        """Форма WineForm містить поле stock та валідує його коректно"""
        from wines.forms import WineForm

        form = WineForm(
            data={
                "title": "New Vintage",
                "winery": "Form Winery",
                "region": "Rhone",
                "year": 2018,
                "wine_type": "red",
                "grape": "Syrah",
                "price": "75.00",
                "stock": 10,
                "rating": 91,
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["stock"], 10)
