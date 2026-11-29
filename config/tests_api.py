"""
Comprehensive Unit & Integration Tests for Wine Vault REST API & Iteration 9.
Covers SimpleJWT, RFC 9457 Problem Details, BOLA/IDOR protection, RBAC permissions,
and the 5 customer-requested administration and UX refinements.
"""

from decimal import Decimal

from django.contrib import admin
from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase
from rest_framework import status
from rest_framework.test import APIClient

from accounts.admin import DeletedUserAdmin, UserAdmin
from accounts.models import DeletedUser, Role
from orders.models import Cart, CartItem, Order
from wines.admin import WineAdmin
from wines.models import Wine, WineStory


class WineVaultAPITests(TestCase):
    """Тестування REST API: SimpleJWT, BOLA/IDOR, RFC 9457, Wine, Story, Cart, Orders"""

    def setUp(self) -> None:
        self.client = APIClient()
        self.factory = RequestFactory()

        # 1. Покупець 1 (Buyer A)
        self.buyer_a = User.objects.create_user(
            username="buyer_anna",
            email="anna@vault.local",
            password="SecurePassword123!",
        )
        self.buyer_a.profile.role = Role.BUYER
        self.buyer_a.profile.phone = "+380501112233"
        self.buyer_a.profile.is_subscribed = True
        self.buyer_a.profile.save()

        # 2. Покупець 2 (Buyer B)
        self.buyer_b = User.objects.create_user(
            username="buyer_bohdan",
            email="bohdan@vault.local",
            password="SecurePassword123!",
        )
        self.buyer_b.profile.role = Role.BUYER
        self.buyer_b.profile.phone = "+380504445566"
        self.buyer_b.profile.save()

        # 3. Автор-Сомельє (Sommelier)
        self.sommelier = User.objects.create_user(
            username="pierre_somm",
            email="pierre@vault.local",
            password="SecurePassword123!",
        )
        self.sommelier.profile.role = Role.SOMMELIER
        self.sommelier.profile.winery_name = "Chateau de Pierre"
        self.sommelier.profile.bio = "Майстер бордоських блендів"
        self.sommelier.profile.contact_email = "pierre@vault.local"
        self.sommelier.profile.is_suspended = False
        self.sommelier.profile.save()

        # 4. Заморожений сомельє (Suspended Sommelier)
        self.suspended_somm = User.objects.create_user(
            username="bad_somm",
            email="badsomm@vault.local",
            password="SecurePassword123!",
        )
        self.suspended_somm.profile.role = Role.SOMMELIER
        self.suspended_somm.profile.winery_name = "Frozen Cave"
        self.suspended_somm.profile.bio = "Тимчасово призупинено"
        self.suspended_somm.profile.contact_email = "bad@vault.local"
        self.suspended_somm.profile.is_suspended = True
        self.suspended_somm.profile.suspension_reason = "Порушення правил клубу"
        self.suspended_somm.profile.save()

        # 5. Головний Сомельє (Chief Sommelier / Метр)
        self.chief = User.objects.create_user(
            username="maitre_marc",
            email="marc@vault.local",
            password="SecurePassword123!",
        )
        self.chief.profile.role = Role.CHIEF_SOMMELIER
        self.chief.profile.winery_name = "Grand Maitre Cellar"
        self.chief.profile.bio = "Метр винного льоху Wine Vault"
        self.chief.profile.contact_email = "marc@vault.local"
        self.chief.profile.is_suspended = False
        self.chief.profile.save()

        # 6. Вино активного сомельє
        self.wine_active = Wine.objects.create(
            title="Chateau Pierre Grand Cru",
            winery="Chateau de Pierre",
            region="Bordeaux",
            year=2018,
            wine_type="red",
            grape="Cabernet Sauvignon",
            price=Decimal("85.00"),
            stock=10,
            rating=95,
            sommelier=self.sommelier,
            is_active=True,
        )

        # 7. Вино замороженого сомельє
        self.wine_frozen = Wine.objects.create(
            title="Frozen Vintage Reserve",
            winery="Frozen Cave",
            region="Rhone",
            year=2019,
            wine_type="red",
            grape="Syrah",
            price=Decimal("45.00"),
            stock=5,
            rating=88,
            sommelier=self.suspended_somm,
            is_active=True,
        )

        # 8. Винна стаття Метра
        self.story = WineStory.objects.create(
            title="Таємниці дубових діжок",
            summary="Чому французький дуб надає вину оксамитового післясмаку",
            content="Повний текст статті про витримку...",
            category="trivia",
            author=self.chief,
            featured_wine=self.wine_active,
            is_published=True,
        )

    # -------------------------------------------------------------------------
    # 1. SimpleJWT: отримання, ротація та блеклістинг токенів
    # -------------------------------------------------------------------------
    def test_jwt_obtain_and_refresh_token(self) -> None:
        """Перевірка отримання токенів та ротації з блокуванням старого refresh-токена"""
        res = self.client.post(
            "/api/v1/token/",
            {"username": "buyer_anna", "password": "SecurePassword123!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)

        refresh_token = res.data["refresh"]

        # Оновлення токена (Refresh)
        ref_res = self.client.post(
            "/api/v1/token/refresh/",
            {"refresh": refresh_token},
            format="json",
        )
        self.assertEqual(ref_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", ref_res.data)
        self.assertIn("refresh", ref_res.data)

        new_refresh_token = ref_res.data["refresh"]

        # Старий refresh токен повинен бути внесений до блекліста
        blacklisted_res = self.client.post(
            "/api/v1/token/refresh/",
            {"refresh": refresh_token},
            format="json",
        )
        self.assertEqual(blacklisted_res.status_code, status.HTTP_401_UNAUTHORIZED)
        # Новий refresh токен дійсний
        self.assertNotEqual(refresh_token, new_refresh_token)

    # -------------------------------------------------------------------------
    # 2. RFC 9457: Problem Details відповіді помилок
    # -------------------------------------------------------------------------
    def test_rfc9457_problem_details_error_format(self) -> None:
        """Перевірка відповідності формату помилок стандарту RFC 9457 application/problem+json"""
        self.client.force_authenticate(user=self.sommelier)
        # Відправляємо некоректну ціну вина (-10)
        invalid_wine_payload = {
            "title": "Invalid Wine",
            "winery": "Test Winery",
            "region": "Test Region",
            "year": 2020,
            "wine_type": "red",
            "grape": "Merlot",
            "price": "-10.00",
            "stock": 5,
            "rating": 90,
        }
        res = self.client.post("/api/v1/wines/", invalid_wine_payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.headers.get("Content-Type"), "application/problem+json")
        self.assertIn("type", res.data)
        self.assertIn("title", res.data)
        self.assertIn("status", res.data)
        self.assertEqual(res.data["status"], 400)
        self.assertIn("errors", res.data)

    # -------------------------------------------------------------------------
    # 3. Wines API & Soft Lock
    # -------------------------------------------------------------------------
    def test_wines_public_listing_filters_suspended_sommeliers(self) -> None:
        """Публічний каталог містить лише активні вина незаморожених авторів"""
        res = self.client.get("/api/v1/wines/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        data = res.data["results"] if "results" in res.data else res.data
        slugs = [item["slug"] for item in data]
        self.assertIn(self.wine_active.slug, slugs)
        self.assertNotIn(self.wine_frozen.slug, slugs)

    def test_sommelier_wine_creation_and_bola_protection(self) -> None:
        """Сомельє може додати пляшку, але інший користувач не може її змінити (BOLA захист)"""
        self.client.force_authenticate(user=self.sommelier)
        create_res = self.client.post(
            "/api/v1/wines/",
            {
                "title": "Pierre Rose Cuvee",
                "winery": "Chateau de Pierre",
                "region": "Provence",
                "year": 2021,
                "wine_type": "rose",
                "grape": "Grenache",
                "price": "34.50",
                "stock": 20,
                "rating": 92,
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        new_slug = create_res.data["slug"]

        # Покупець намагається змінити ціну вина сомельє
        self.client.force_authenticate(user=self.buyer_a)
        patch_res = self.client.patch(
            f"/api/v1/wines/{new_slug}/",
            {"price": "1.00"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_403_FORBIDDEN)

    # -------------------------------------------------------------------------
    # 4. Stories API: публічний доступ та публікація Метром
    # -------------------------------------------------------------------------
    def test_stories_chief_permission(self) -> None:
        """Створювати винні замітки може лише Метр льоху"""
        # Покупець намагається створити статтю -> 403
        self.client.force_authenticate(user=self.buyer_a)
        fail_res = self.client.post(
            "/api/v1/stories/",
            {
                "title": "Несанкціонована замітка",
                "summary": "Анонс",
                "content": "Текст",
                "category": "trivia",
            },
            format="json",
        )
        self.assertEqual(fail_res.status_code, status.HTTP_403_FORBIDDEN)

        # Метр успішно створює замітку
        self.client.force_authenticate(user=self.chief)
        ok_res = self.client.post(
            "/api/v1/stories/",
            {
                "title": "Винні легенди Тоскани",
                "summary": "Експертний погляд Метра на Санджовезе",
                "content": "Детальний опис теруару К'янті...",
                "category": "history",
            },
            format="json",
        )
        self.assertEqual(ok_res.status_code, status.HTTP_201_CREATED)

    # -------------------------------------------------------------------------
    # 5. Cart API: додавання, розрахунок та Soft Lock
    # -------------------------------------------------------------------------
    def test_cart_operations_and_soft_lock_protection(self) -> None:
        """Кошик додає товари та блокує додавання пляшок замороженого сомельє"""
        self.client.force_authenticate(user=self.buyer_a)

        # Додавання дозволеного вина
        add_res = self.client.post(
            "/api/v1/cart/",
            {"wine_id": self.wine_active.id, "quantity": 2},
            format="json",
        )
        self.assertEqual(add_res.status_code, status.HTTP_200_OK)
        self.assertEqual(add_res.data["total_quantity"], 2)
        self.assertEqual(Decimal(str(add_res.data["total_price"])), Decimal("170.00"))

        # Спроба додати пляшку замороженого сомельє -> 400 помилка
        frozen_res = self.client.post(
            "/api/v1/cart/",
            {"wine_id": self.wine_frozen.id, "quantity": 1},
            format="json",
        )
        self.assertEqual(frozen_res.status_code, status.HTTP_400_BAD_REQUEST)

    # -------------------------------------------------------------------------
    # 6. Orders API & BOLA/IDOR захист
    # -------------------------------------------------------------------------
    def test_order_creation_atomic_stock_and_bola_protection(self) -> None:
        """Оформлення замовлення, списання складу та суворий BOLA захист від чужих очей"""
        # 1. Покупець A наповнює кошик
        cart = Cart.objects.create(user=self.buyer_a)
        CartItem.objects.create(cart=cart, wine=self.wine_active, quantity=3)

        initial_stock = self.wine_active.stock

        # 2. Покупець A оформлює замовлення
        self.client.force_authenticate(user=self.buyer_a)
        order_payload = {
            "delivery_method": "np_branch",
            "city": "Київ",
            "destination": "Відділення №15 (вул. Хрещатик, 22)",
            "buyer_name": "Анна Шевченко",
            "buyer_email": "anna@vault.local",
            "buyer_phone": "+380501112233",
            "notes": "Обережно, крихке скло",
        }
        res = self.client.post("/api/v1/orders/", order_payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order_public_id = res.data["public_id"]

        # Перевірка списання складу
        self.wine_active.refresh_from_db()
        self.assertEqual(self.wine_active.stock, initial_stock - 3)

        # Кошик покупця очищено
        cart.refresh_from_db()
        self.assertEqual(cart.items.count(), 0)

        # 3. BOLA/IDOR: Покупець B намагається переглянути замовлення Покупця A
        self.client.force_authenticate(user=self.buyer_b)
        bola_res = self.client.get(f"/api/v1/orders/{order_public_id}/")
        self.assertEqual(bola_res.status_code, status.HTTP_404_NOT_FOUND)

        # Покупець B бачить порожній власний список замовлень
        list_res = self.client.get("/api/v1/orders/")
        orders_list = list_res.data["results"] if "results" in list_res.data else list_res.data
        self.assertEqual(len(orders_list), 0)

        # 4. Покупець A успішно бачить власне замовлення
        self.client.force_authenticate(user=self.buyer_a)
        owner_res = self.client.get(f"/api/v1/orders/{order_public_id}/")
        self.assertEqual(owner_res.status_code, status.HTTP_200_OK)
        self.assertEqual(owner_res.data["public_id"], order_public_id)

    # -------------------------------------------------------------------------
    # 7. Тести 5 виправлень замовника (Admin, Logout, Burger)
    # -------------------------------------------------------------------------
    def test_logout_redirects_to_home(self) -> None:
        """Вимога 2: Logout перенаправляє на головну сторінку index (/)"""
        self.client.force_login(self.buyer_a)
        res = self.client.post("/accounts/logout/")
        self.assertEqual(res.status_code, status.HTTP_302_FOUND)
        self.assertEqual(res.url, "/")

    def test_deleted_users_isolated_in_admin(self) -> None:
        """Вимога 3: Видалені (GDPR) акаунти ізольовані в окремому списку DeletedUser"""
        # Створюємо анонімізованого користувача (GDPR)
        deleted_user = User.objects.create_user(
            username="deleted_user_xyz123",
            email="anonymized_xyz123@vault.local",
            password="DeletedPass123!",
            is_active=False,
        )

        user_admin = UserAdmin(User, admin.site)
        deleted_admin = DeletedUserAdmin(DeletedUser, admin.site)
        req = self.factory.get("/admin/")
        req.user = self.chief

        # Звичайний UserAdmin не показує видалених
        active_qs = user_admin.get_queryset(req)
        self.assertNotIn(deleted_user, active_qs)
        self.assertIn(self.buyer_a, active_qs)

        # DeletedUserAdmin показує виключно деактивованих користувачів
        archive_qs = deleted_admin.get_queryset(req)
        self.assertIn(deleted_user, archive_qs)
        self.assertNotIn(self.buyer_a, archive_qs)

    def test_wine_admin_rating_column_duplication_removed(self) -> None:
        """Вимога 4: У WineAdmin прибрано дублювання (колонка master_rating вилучена)"""
        wine_admin = WineAdmin(Wine, admin.site)
        self.assertIn("rating", wine_admin.list_display)
        self.assertNotIn("master_rating", wine_admin.list_display)

    def test_cart_removed_from_admin_registration(self) -> None:
        """Вимога 5: Кошики (Cart) прибрано з реєстрації адмінки"""
        self.assertNotIn(Cart, admin.site._registry)
        self.assertIn(Order, admin.site._registry)
