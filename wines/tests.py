from decimal import Decimal

from django.contrib.auth.models import Permission, User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import StoryCategory, Wine, WineQuestion, WineStory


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


class WineStoryTests(TestCase):
    """Тести для функціоналу «А чи ви знали?..» (WineStory) — Ітерація 4"""

    def setUp(self) -> None:
        self.buyer = User.objects.create_user(
            username="buyer_user",
            password="pass_buyer_123",
        )
        self.buyer.profile.role = "buyer"
        self.buyer.profile.save()

        self.sommelier = User.objects.create_user(
            username="sommelier_regular",
            password="pass_sommelier_123",
        )
        self.sommelier.profile.role = "sommelier"
        self.sommelier.profile.save()

        self.chief = User.objects.create_user(
            username="chief_maitre",
            password="pass_chief_123",
        )
        self.chief.profile.role = "chief"
        self.chief.profile.save()

        self.wine = Wine.objects.create(
            title="Château d'Yquem Sauternes",
            winery="Château d'Yquem",
            region="Bordeaux, France",
            year=2010,
            wine_type="dessert",
            grape="Semillon, Sauvignon Blanc",
            price=Decimal("450.00"),
            rating=99,
            sommelier=self.sommelier,
        )

        self.story = WineStory.objects.create(
            title="Чому витримане вино має осад?",
            category=StoryCategory.TRIVIA,
            summary="Винний камінь та таніни: ознака благородства чи дефект?",
            content="Осад у пляшці старого вінтажу свідчить про природну еволюцію вина...",
            author=self.chief,
            featured_wine=self.wine,
            is_published=True,
        )

    def test_wine_story_slug_and_absolute_url(self) -> None:
        """Слаг генерується автоматично з транслітерацією та унікальним суфіксом"""
        self.assertTrue(self.story.slug.startswith("chomu-vytrymane-vyno-maye-osad-"))
        self.assertEqual(
            self.story.get_absolute_url(),
            reverse("blog-detail", kwargs={"slug": self.story.slug}),
        )

    def test_blog_view_and_three_card_pagination(self) -> None:
        """Сторінка блогу відображає одну повну статтю та 3 плитки з пагінацією внизу"""
        # Створюємо 4 додаткові опубліковані статті
        for i in range(1, 5):
            WineStory.objects.create(
                title=f"Цікавий факт #{i}",
                category=StoryCategory.TRIVIA,
                summary=f"Короткий опис для картки #{i}",
                content=f"Повний текст статті #{i}...",
                author=self.chief,
                is_published=True,
            )

        # 1. Доступ до /blog/ показує найсвіжішу статтю в повному обсязі
        response = self.client.get(reverse("blog"))
        self.assertEqual(response.status_code, 200)
        # Перевірка специфічного заголовка з підзаголовком у span
        self.assertContains(response, "А чи ви знали?..")
        self.assertContains(
            response,
            "Цікаві відомості про вино, виноробство, винні регіони, традиції",
        )
        # Перевірка наявності блоку «Дивитися більше статей»
        self.assertContains(response, "Дивитися більше статей")
        # На першій сторінці рівно 3 плитки інших статей
        self.assertEqual(len(response.context["other_stories"]), 3)
        self.assertTrue(response.context["is_paginated"])

        # 2. Перехід на другу сторінку пагінації ?page=2
        resp_page2 = self.client.get(reverse("blog") + "?page=2")
        self.assertEqual(resp_page2.status_code, 200)
        self.assertEqual(len(resp_page2.context["other_stories"]), 1)

    def test_wine_story_detail_view_includes_featured_wine(self) -> None:
        """Детальна сторінка статті показує рекомендовану пляшку"""
        response = self.client.get(self.story.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Чому витримане вино має осад?")
        self.assertContains(response, "Château d&#x27;Yquem Sauternes")
        self.assertContains(response, "Рекомендована пляшка до цієї історії")

    def test_formatted_content_xss_protection(self) -> None:
        """Перевірка захисту від XSS-ін'єкцій у formatted_content: будь-які теги екрануються"""
        xss_payload = '<img src=x onerror="alert(1)">\n\n<script>alert("hack")</script>'
        story = WineStory.objects.create(
            title="XSS Test Story",
            category=StoryCategory.TRIVIA,
            summary="Testing XSS sanitization",
            content=xss_payload,
            author=self.chief,
            is_published=True,
        )
        formatted = story.formatted_content
        self.assertNotIn("<img", formatted)
        self.assertNotIn("<script>", formatted)
        self.assertIn("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;", formatted)
        self.assertIn("&lt;script&gt;", formatted)

    def test_story_creation_permissions(self) -> None:
        """Лише Головний Сомельє або Адмін може створити статтю"""
        create_url = reverse("story-create")

        # 1. Анонімний користувач -> редирект на логін
        anon_resp = self.client.get(create_url)
        self.assertEqual(anon_resp.status_code, 302)
        self.assertIn("/accounts/login/", anon_resp.headers["Location"])

        # 2. Покупець -> редирект з помилкою доступу
        self.client.force_login(self.buyer)
        buyer_resp = self.client.get(create_url)
        self.assertEqual(buyer_resp.status_code, 302)
        self.assertEqual(buyer_resp.headers["Location"], reverse("blog"))

        # 3. Звичайний сомельє -> редирект з помилкою доступу
        self.client.force_login(self.sommelier)
        somm_resp = self.client.get(create_url)
        self.assertEqual(somm_resp.status_code, 302)
        self.assertEqual(somm_resp.headers["Location"], reverse("blog"))

        # 4. Головний сомельє (Метр) -> успішний доступ 200
        self.client.force_login(self.chief)
        chief_resp = self.client.get(create_url)
        self.assertEqual(chief_resp.status_code, 200)

        # 5. Успішне створення статті Метром
        post_resp = self.client.post(
            create_url,
            data={
                "title": "Ідеальна температура подачі Бургундії",
                "category": StoryCategory.TIPS,
                "summary": "Чому піно нуар не любить занадто високих температур",
                "content": (
                    "Оптимальна температура для червоної Бургундії становить "
                    "14-16 градусів..."
                ),
                "featured_wine": self.wine.pk,
                "is_published": True,
            },
        )
        self.assertEqual(post_resp.status_code, 302)
        new_story = WineStory.objects.get(title="Ідеальна температура подачі Бургундії")
        self.assertEqual(new_story.author, self.chief)
        self.assertEqual(new_story.featured_wine, self.wine)

    def test_story_update_and_delete_by_chief(self) -> None:
        """Метр може редагувати та видаляти свої публікації"""
        self.client.force_login(self.chief)

        update_url = reverse("story-update", kwargs={"slug": self.story.slug})
        upd_resp = self.client.post(
            update_url,
            data={
                "title": "Чому витримане вино має осад? (Оновлено)",
                "category": StoryCategory.TRIVIA,
                "summary": self.story.summary,
                "content": self.story.content,
                "is_published": True,
            },
        )
        self.assertEqual(upd_resp.status_code, 302)
        self.story.refresh_from_db()
        self.assertEqual(self.story.title, "Чому витримане вино має осад? (Оновлено)")

        delete_url = reverse("story-delete", kwargs={"slug": self.story.slug})
        del_resp = self.client.post(delete_url)
        self.assertEqual(del_resp.status_code, 302)
        self.assertFalse(WineStory.objects.filter(pk=self.story.pk).exists())


class SoftLockAndConsultationTests(TestCase):
    """Тести для Ітерації 5: Soft Lock UX, Апеляції та форма «Покупець ➔ Сомельє»"""

    def setUp(self) -> None:
        self.buyer = User.objects.create_user(
            username="test_buyer",
            password="pass_buyer_123",
            email="buyer@test.local",
        )
        self.buyer.profile.role = "buyer"
        self.buyer.profile.save()

        self.sommelier = User.objects.create_user(
            username="sommelier_softlock",
            password="pass_somm_123",
        )
        self.sommelier.profile.role = "sommelier"
        self.sommelier.profile.save()

        self.chief = User.objects.create_user(
            username="chief_moderator",
            password="pass_chief_123",
        )
        self.chief.profile.role = "chief"
        self.chief.profile.save()

        self.wine = Wine.objects.create(
            title="Vintage Reserve Barolo",
            winery="Piedmont Cellars",
            region="Piedmont, Italy",
            year=2016,
            wine_type="red",
            grape="Nebbiolo",
            price=Decimal("120.00"),
            rating=95,
            sommelier=self.sommelier,
        )

    def test_soft_lock_restricts_suspended_sommelier(self) -> None:
        """Заблокований сомельє бачить заморожений льох і не може додавати/редагувати вина"""
        self.sommelier.profile.is_suspended = True
        self.sommelier.profile.suspension_reason = "Порушення правил дегустації шато"
        self.sommelier.profile.save()

        self.client.force_login(self.sommelier)

        # 1. Перегляд власного льоху — 200, але є банер блокування та клас wine-card--suspended
        cellar_resp = self.client.get(reverse("wine-list"))
        self.assertEqual(cellar_resp.status_code, 200)
        self.assertContains(cellar_resp, "Дію ліцензії сомельє тимчасово призупинено")
        self.assertContains(cellar_resp, "Порушення правил дегустації шато")
        self.assertContains(cellar_resp, "wine-card--suspended")
        self.assertContains(cellar_resp, "Подати апеляцію до Метра")

        # 2. Спроба додати нове вино -> блокується редиректом
        create_resp = self.client.get(reverse("wine-create"))
        self.assertEqual(create_resp.status_code, 302)
        self.assertEqual(create_resp.headers["Location"], reverse("wine-list"))

        # 3. Спроба редагувати існуюче вино -> блокується редиректом
        update_resp = self.client.get(reverse("wine-update", kwargs={"pk": self.wine.pk}))
        self.assertEqual(update_resp.status_code, 302)
        self.assertEqual(update_resp.headers["Location"], reverse("wine-list"))

    def test_chief_inquiry_flow_and_reinstatement(self) -> None:
        """Подання апеляції сомельє та її розгляд Метром із розблокуванням у кабінеті"""
        self.sommelier.profile.is_suspended = True
        self.sommelier.profile.save()

        self.client.force_login(self.sommelier)

        # 1. Сомельє подає апеляцію
        inquiry_url = reverse("inquiry-create")
        post_resp = self.client.post(
            inquiry_url,
            data={
                "subject": "Апеляція щодо лабораторного аналізу кислотності",
                "message": (
                    "Надаю протокол незалежної лабораторії. "
                    "Прошу переглянути рішення Метра."
                ),
            },
        )
        self.assertEqual(post_resp.status_code, 302)

        from accounts.models import ChiefInquiry
        inquiry = ChiefInquiry.objects.get(sommelier=self.sommelier)
        self.assertEqual(inquiry.status, "pending")

        # 2. Метр заходить у кабінет модератора
        self.client.force_login(self.chief)
        dash_resp = self.client.get(reverse("maitre-dashboard"))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, "Кабінет Модератора Метра")
        self.assertContains(dash_resp, "Апеляція щодо лабораторного аналізу кислотності")

        # 3. Метр задовольняє апеляцію та розблоковує сомельє
        resolve_url = reverse("inquiry-resolve", kwargs={"pk": inquiry.pk})
        res_resp = self.client.post(
            resolve_url,
            data={
                "resolution": "resolve",
                "maitre_response": "Протокол перевірено, зауважень немає. Ліцензію відновлено.",
            },
        )
        self.assertEqual(res_resp.status_code, 302)

        # Перевіряємо що сомельє розблоковано
        self.sommelier.profile.refresh_from_db()
        self.assertFalse(self.sommelier.profile.is_suspended)

        inquiry.refresh_from_db()
        self.assertEqual(inquiry.status, "resolved")

    def test_wine_question_and_answer_consultation(self) -> None:
        """Покупець задає питання про вино, сомельє відповідає, і воно публікується"""
        # 1. Покупець надсилає запитання зі сторінки вина
        question_url = reverse("wine-question", kwargs={"slug": self.wine.slug})
        post_resp = self.client.post(
            question_url,
            data={
                "sender_name": "Іван Поціновувач",
                "sender_email": "ivan@tasting.local",
                "question": "Чи потрібно декантувати це Бароло 2016 року?",
            },
        )
        self.assertEqual(post_resp.status_code, 302)

        question = WineQuestion.objects.get(wine=self.wine)
        self.assertEqual(question.sender_name, "Іван Поціновувач")
        self.assertFalse(question.is_answered)

        # 2. Сомельє відповідає на запитання
        self.client.force_login(self.sommelier)
        answer_url = reverse("wine-answer", kwargs={"pk": question.pk})
        ans_resp = self.client.post(
            answer_url,
            data={
                "answer": "Так, рекомендую декантувати щонайменше 2 години перед подачею.",
            },
        )
        self.assertEqual(ans_resp.status_code, 302)

        question.refresh_from_db()
        self.assertTrue(question.is_answered)
        self.assertIn("щонайменше 2 години", question.answer)

        # 3. Публічний перегляд дегустаційного паспорта показує запитання та відповідь
        detail_resp = self.client.get(self.wine.get_absolute_url())
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "Чи потрібно декантувати це Бароло 2016 року?")
        self.assertContains(detail_resp, "Так, рекомендую декантувати щонайменше 2 години")

    def test_reinstate_syncs_rejected_appeals_and_separates_history_tab(self) -> None:
        """Відновлення ліцензії прибирає апеляцію з «Відхилено», а «Активні» не показують історію"""
        from accounts.models import ChiefInquiry, InquiryStatus

        self.sommelier.profile.is_suspended = True
        self.sommelier.profile.save()
        appeal = ChiefInquiry.objects.create(
            sommelier=self.sommelier,
            subject="Відхилена раніше апеляція",
            message="Прошу відновити ліцензію",
            status=InquiryStatus.REJECTED,
            maitre_response="Потрібно уточнити документи",
        )

        # За замовчуванням «Активні» не показують завершену історію, а «Історія» показує
        self.client.force_login(self.chief)
        active_resp = self.client.get(reverse("maitre-dashboard"))
        self.assertNotContains(active_resp, "Відхилена раніше апеляція")
        history_resp = self.client.get(reverse("maitre-dashboard") + "?status=history")
        self.assertContains(history_resp, "Відхилена раніше апеляція")

        # Метр відновлює ліцензію в один клік ➔ апеляція зникає з «Відхилено»
        reinstate_url = reverse(
            "sommelier-reinstate", kwargs={"pk": self.sommelier.profile.pk}
        )
        self.client.post(reinstate_url)
        appeal.refresh_from_db()
        self.assertEqual(appeal.status, InquiryStatus.RESOLVED)
        rejected_resp = self.client.get(reverse("maitre-dashboard") + "?status=rejected")
        self.assertNotContains(rejected_resp, "Відхилена раніше апеляція")



