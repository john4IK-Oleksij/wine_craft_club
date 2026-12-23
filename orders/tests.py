from __future__ import annotations

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from wines.models import Wine

from .models import Cart, DeliveryMethod, Order, OrderItem, OrderStatus

User = get_user_model()


class CartAndOrderTests(TestCase):
    """Тестування кошика, оформлення замовлення, Soft Lock та списання складу (Ітерація 7)"""

    def setUp(self) -> None:
        # Сомельє А
        self.sommelier = User.objects.create_user(
            username="vigneron_pierre",
            email="pierre@domaine.fr",
            password="testpassword123",
        )
        self.sommelier.profile.role = Role.SOMMELIER
        self.sommelier.profile.winery_name = "Domaine Pierre"
        self.sommelier.profile.save()

        # Покупець
        self.buyer = User.objects.create_user(
            username="buyer_oleksiy",
            email="oleksiy@vault.ua",
            password="testpassword123",
        )

        # Вино в наявності (10 шт.)
        self.wine = Wine.objects.create(
            title="Château Reserve 2020",
            winery="Domaine Pierre",
            region="Bordeaux",
            year=2020,
            wine_type="red",
            grape="Cabernet Sauvignon",
            price=Decimal("1200.00"),
            stock=10,
            sommelier=self.sommelier,
            is_active=True,
        )

    def test_cart_item_addition_and_totals(self) -> None:
        """Перевірка додавання пляшки до кошика та розрахунку загальної вартості"""
        self.client.login(username="buyer_oleksiy", password="testpassword123")
        response = self.client.post(
            reverse("cart-add", kwargs={"wine_id": self.wine.pk}),
            {"quantity": 2},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)

        cart = Cart.objects.get(user=self.buyer)
        self.assertEqual(cart.total_quantity, 2)
        self.assertEqual(cart.total_price, Decimal("2400.00"))
        self.assertTrue(cart.is_checkout_ready)

    def test_cart_blocks_suspended_sommelier_wine(self) -> None:
        """Реакція кошика на блокування сомельє: автоблокування оформлення (Ітерація 7.2)"""
        self.client.login(username="buyer_oleksiy", password="testpassword123")
        # Додаємо вино у кошик
        self.client.post(
            reverse("cart-add", kwargs={"wine_id": self.wine.pk}),
            {"quantity": 1},
        )
        cart = Cart.objects.get(user=self.buyer)
        self.assertTrue(cart.is_checkout_ready)

        # Метр заморожує ліцензію сомельє (Soft Lock)
        self.sommelier.profile.is_suspended = True
        self.sommelier.profile.suspension_reason = "Аудит якості вінтажу"
        self.sommelier.profile.save()

        # Перевірка: кошик реагує на блокування
        self.assertTrue(cart.has_suspended_items)
        self.assertFalse(cart.is_checkout_ready)
        self.assertEqual(cart.total_price, Decimal("0.00"))

        # Спроба оформлення замовлення із заблокованим товаром повертає у кошик
        checkout_response = self.client.get(reverse("checkout"), follow=True)
        self.assertRedirects(checkout_response, reverse("cart"))

    def test_cart_update_and_remove(self) -> None:
        """Перевірка оновлення кількості та видалення позиції"""
        self.client.login(username="buyer_oleksiy", password="testpassword123")
        self.client.post(
            reverse("cart-add", kwargs={"wine_id": self.wine.pk}),
            {"quantity": 1},
        )
        cart = Cart.objects.get(user=self.buyer)
        item = cart.items.first()
        self.assertIsNotNone(item)

        # Збільшення кількості до 4
        self.client.post(
            reverse("cart-update", kwargs={"item_id": item.pk}),
            {"quantity": 4},
        )
        item.refresh_from_db()
        self.assertEqual(item.quantity, 4)

        # Видалення позиції
        self.client.post(reverse("cart-remove", kwargs={"item_id": item.pk}))
        self.assertEqual(cart.items.count(), 0)

    def test_atomic_checkout_and_stock_deduction(self) -> None:
        """Перевірка Checkout, атомарного списання F('stock') - qty та очищення кошика"""
        self.client.login(username="buyer_oleksiy", password="testpassword123")
        self.client.post(
            reverse("cart-add", kwargs={"wine_id": self.wine.pk}),
            {"quantity": 3},
        )

        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("checkout"),
                {
                    "buyer_name": "Олексій Покупець",
                    "buyer_email": "oleksiy@vault.ua",
                    "buyer_phone": "+38 (050) 999-88-77",
                    "delivery_method": DeliveryMethod.NOVA_POSHTA_BRANCH,
                    "city": "Київ",
                    "destination": "Відділення №15 (вул. Велика Васильківська)",
                    "notes": "Обережно, крихке!",
                },
                follow=True,
            )

        self.assertEqual(response.status_code, 200)

        # Перевірка створеного замовлення
        order = Order.objects.get(buyer_email="oleksiy@vault.ua")
        self.assertEqual(order.user, self.buyer)
        self.assertEqual(order.status, OrderStatus.PENDING)
        self.assertEqual(order.total_price, Decimal("3600.00"))
        self.assertEqual(order.items.count(), 1)

        item = order.items.first()
        self.assertIsNotNone(item)
        self.assertEqual(item.wine_title, "Château Reserve 2020")
        self.assertEqual(item.quantity, 3)

        # Перевірка атомарного списання залишку: 10 - 3 = 7
        self.wine.refresh_from_db()
        self.assertEqual(self.wine.stock, 7)

        # Кошик повинен бути порожнім
        cart = Cart.objects.get(user=self.buyer)
        self.assertEqual(cart.items.count(), 0)

        # Перевірка відправки листа покупцю з прикріпленим PDF-паспортом
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertIn("oleksiy@vault.ua", sent.to)
        self.assertIn(f"#{order.pk}", sent.subject)
        self.assertEqual(len(sent.attachments), 1)
        filename, content, mimetype = sent.attachments[0]
        self.assertTrue(filename.endswith(".pdf"))
        self.assertEqual(mimetype, "application/pdf")
        self.assertTrue(content.startswith(b"%PDF"))

    def test_order_detail_and_tracking(self) -> None:
        """Перевірка сторінки відстеження та списку замовлень (Ітерація 7.5)"""
        order = Order.objects.create(
            user=self.buyer,
            buyer_name="Олексій",
            buyer_email="oleksiy@vault.ua",
            buyer_phone="+380501234567",
            delivery_method=DeliveryMethod.NOVA_POSHTA_LOCKER,
            city="Львів",
            destination="Поштомат №2345",
            tracking_number="20450987654321",
            status=OrderStatus.SHIPPED,
            total_price=Decimal("1200.00"),
        )

        # Захист IDOR: неавторизований доступ перенаправляє на login
        anon_response = self.client.get(order.get_absolute_url())
        self.assertEqual(anon_response.status_code, 302)

        # Авторизований покупець успішно переглядає власне замовлення
        self.client.login(username="buyer_oleksiy", password="testpassword123")
        response = self.client.get(order.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "20450987654321")
        self.assertContains(response, "Передано в доставку")

        # Перевірка сторінки списку замовлень покупця
        list_response = self.client.get(reverse("order-list"))
        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, f"Замовлення #{order.pk}")

    def test_order_passport_pdf_generation_and_download(self) -> None:
        """Перевірка генерації та завантаження PDF-паспорта замовлення (Ітерація 8)"""
        order = Order.objects.create(
            user=self.buyer,
            buyer_name="Олексій Покупець",
            buyer_email="oleksiy@vault.ua",
            buyer_phone="+380501234567",
            delivery_method=DeliveryMethod.NOVA_POSHTA_BRANCH,
            city="Київ",
            destination="Відділення №15",
            total_price=Decimal("2400.00"),
        )
        OrderItem.objects.create(
            order=order,
            wine=self.wine,
            wine_title=self.wine.title,
            winery_name=self.wine.winery,
            unit_price=self.wine.price,
            quantity=2,
            subtotal=Decimal("2400.00"),
        )

        # 1. Авторизований власник завантажує PDF
        self.client.login(username="buyer_oleksiy", password="testpassword123")
        pdf_url = reverse("order-passport-pdf", kwargs={"public_id": order.public_id})
        response = self.client.get(pdf_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment; filename=", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF"))

        # 2. Перевірка BOLA-захисту: сторонній користувач не має доступу до чужого паспорта
        User.objects.create_user(
            username="other_buyer", password="testpassword123"
        )
        self.client.login(username="other_buyer", password="testpassword123")
        other_response = self.client.get(pdf_url)
        self.assertRedirects(other_response, reverse("index"))

    def test_sommelier_cannot_add_own_wine_to_cart(self) -> None:
        """Сомельє не може додати власне вино до кошика (заборона самопокупки)"""
        self.client.login(username="vigneron_pierre", password="testpassword123")
        response = self.client.post(
            reverse("cart-add", kwargs={"wine_id": self.wine.pk}),
            {"quantity": 1, "ajax": "1"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Cart.objects.filter(user=self.sommelier).exists())

    def test_duplicate_cart_add_does_not_increment_quantity(self) -> None:
        """Повторний клік «До кошика» не збільшує кількість — зміна лише в кошику"""
        self.client.login(username="buyer_oleksiy", password="testpassword123")
        url = reverse("cart-add", kwargs={"wine_id": self.wine.pk})
        self.client.post(url, {"quantity": 1, "ajax": "1"})
        second = self.client.post(url, {"quantity": 1, "ajax": "1"})
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json().get("status"), "already_in_cart")
        cart = Cart.objects.get(user=self.buyer)
        self.assertEqual(cart.total_quantity, 1)

    def test_guest_checkout_redirects_to_signup(self) -> None:
        """Гість перенаправляється на сторінку реєстрації перед оформленням замовлення"""
        response = self.client.get(reverse("checkout"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("signup"), response.url)

    def test_sommelier_cannot_forge_master_rating_via_api(self) -> None:
        """Сомельє не може змінити експертну оцінку Метра (master_rating) через REST API"""
        self.client.force_login(self.sommelier)
        resp = self.client.patch(
            f"/api/v1/wines/{self.wine.slug}/",
            {"master_rating": 100, "is_active": False},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        self.wine.refresh_from_db()
        self.assertIsNone(self.wine.master_rating)
        self.assertTrue(self.wine.is_active)

    def test_web_login_rate_limiting_blocks_brute_force(self) -> None:
        """Веб-логін блокує перебір паролів (HTTP 429 після 5 невдалих спроб)"""
        from django.core.cache import cache

        cache.clear()
        login_url = reverse("login")
        for _ in range(5):
            r = self.client.post(
                login_url,
                {"username": "buyer_oleksiy", "password": "wrong_password"},
                REMOTE_ADDR="198.51.100.42",
            )
            self.assertEqual(r.status_code, 200)

        blocked = self.client.post(
            login_url,
            {"username": "buyer_oleksiy", "password": "wrong_password"},
            REMOTE_ADDR="198.51.100.42",
        )
        self.assertEqual(blocked.status_code, 429)
        cache.clear()
