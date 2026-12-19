from __future__ import annotations

from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import Role
from orders.models import Cart, CartItem
from wines.models import Wine


class NPlusOneQueryRegressionTests(TestCase):
    """Регресійні тести на відсутність проблеми N+1 на вітрині, в адмінці та у кошику"""

    def _create_sommelier_and_wine(self, idx: int) -> Wine:
        somm = User.objects.create_user(
            username=f"somm_n1_{idx}",
            email=f"somm_n1_{idx}@vault.ua",
            password="StrongPassword123!",
        )
        somm.profile.role = Role.SOMMELIER
        somm.profile.winery_name = f"Winery {idx}"
        somm.profile.is_suspended = False
        somm.profile.save()
        return Wine.objects.create(
            title=f"Vintage Reserve {idx}",
            winery=f"Winery {idx}",
            region="Закарпаття",
            year=2020,
            wine_type="red",
            grape="Cabernet Sauvignon",
            price=Decimal("450.00"),
            stock=10,
            rating=92,
            sommelier=somm,
            is_active=True,
        )

    def test_index_view_constant_queries_no_n_plus_one(self) -> None:
        """Головна вітрина виконує сталу кількість SQL-запитів незалежно від кількості вин"""
        self._create_sommelier_and_wine(1)
        self._create_sommelier_and_wine(2)

        with CaptureQueriesContext(connection) as ctx_small:
            resp_small = self.client.get(reverse("index"))
        self.assertEqual(resp_small.status_code, 200)

        for idx in range(3, 7):
            self._create_sommelier_and_wine(idx)

        with CaptureQueriesContext(connection) as ctx_large:
            resp_large = self.client.get(reverse("index"))
        self.assertEqual(resp_large.status_code, 200)

        self.assertEqual(
            len(ctx_small),
            len(ctx_large),
            f"Виявлено N+1 на головній вітрині: {len(ctx_small)} vs {len(ctx_large)} запитів",
        )

    def test_user_admin_changelist_constant_queries_no_n_plus_one(self) -> None:
        """Список користувачів у Django Admin не робить N+1 запитів до profile та groups"""
        admin_user = User.objects.create_superuser(
            username="super_n1",
            email="super_n1@vault.ua",
            password="StrongPassword123!",
        )
        group = Group.objects.create(name="Test Group N1")
        self.client.force_login(admin_user)

        for idx in range(1, 3):
            u = User.objects.create_user(username=f"u_n1_{idx}", password="StrongPassword123!")
            u.groups.add(group)

        with CaptureQueriesContext(connection) as ctx_small:
            r1 = self.client.get("/admin/auth/user/")
        self.assertEqual(r1.status_code, 200)

        for idx in range(3, 8):
            u = User.objects.create_user(username=f"u_n1_{idx}", password="StrongPassword123!")
            u.groups.add(group)

        with CaptureQueriesContext(connection) as ctx_large:
            r2 = self.client.get("/admin/auth/user/")
        self.assertEqual(r2.status_code, 200)

        self.assertEqual(
            len(ctx_small),
            len(ctx_large),
            f"Виявлено N+1 у UserAdmin: {len(ctx_small)} vs {len(ctx_large)} запитів",
        )

    def test_cart_detail_constant_queries_no_n_plus_one(self) -> None:
        """Сторінка кошика виконує сталу кількість SQL-запитів незалежно від кількості позицій"""
        buyer = User.objects.create_user(username="buyer_n1", password="StrongPassword123!")
        cart = Cart.objects.create(user=buyer)
        self.client.force_login(buyer)

        for idx in range(1, 3):
            CartItem.objects.create(
                cart=cart, wine=self._create_sommelier_and_wine(100 + idx), quantity=1
            )

        with CaptureQueriesContext(connection) as ctx_small:
            r1 = self.client.get(reverse("cart"))
        self.assertEqual(r1.status_code, 200)

        for idx in range(3, 7):
            CartItem.objects.create(
                cart=cart, wine=self._create_sommelier_and_wine(100 + idx), quantity=1
            )

        with CaptureQueriesContext(connection) as ctx_large:
            r2 = self.client.get(reverse("cart"))
        self.assertEqual(r2.status_code, 200)

        self.assertEqual(
            len(ctx_small),
            len(ctx_large),
            f"Виявлено N+1 у CartDetailView: {len(ctx_small)} vs {len(ctx_large)} запитів",
        )
