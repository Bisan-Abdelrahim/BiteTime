from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework.test import APITestCase

from menu.models import Category, MenuItem
from restaurant.models import Table, TableSession


User = get_user_model()


class RestaurantIntegrationTests(APITestCase):

    def setUp(self):

        self.password = "BiteTime!Integration2026"

        self.waiter = User.objects.create_user(
            username="integration_waiter",
            password=self.password,
            role="WAITER",
        )

        self.chef = User.objects.create_user(
            username="integration_chef",
            password=self.password,
            role="CHEF",
        )

        self.table = Table.objects.create(
            number=60,
            capacity=4,
        )

        category = Category.objects.create(
            name="Integration Food",
        )

        self.dish = MenuItem.objects.create(
            category=category,
            name="Pizza",
            price=Decimal("25.00"),
            estimated_prep_minutes=15,
        )

    def login(self, username):

        self.client.credentials()

        response = self.client.post(
            reverse("login"),
            {
                "username": username,
                "password": self.password,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=(
                f"Bearer {response.data['access']}"
            )
        )

    def register_customer(self, username):

        self.client.credentials()

        response = self.client.post(
            reverse("register"),
            {
                "username": username,
                "email": f"{username}@example.com",
                "first_name": "Test",
                "last_name": "Customer",
                "password": self.password,
                "password_confirm": self.password,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data,
        )

    def test_complete_restaurant_workflow(self):

        # 1. Waiter starts shift

        self.login("integration_waiter")

        response = self.client.post(
            reverse("shift-start")
        )

        self.assertEqual(response.status_code, 201)

        # 2. Customer registers and selects table

        self.register_customer("integration_customer")

        self.login("integration_customer")

        response = self.client.post(
            reverse("table-select"),
            {"table_id": self.table.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        session_id = response.data["session_id"]
        join_code = response.data["join_code"]

        self.assertEqual(
            response.data["waiter"]["id"],
            self.waiter.pk,
        )

        # 3. Customer calls waiter

        response = self.client.post(
            reverse("call-waiter", args=[session_id])
        )

        self.assertEqual(response.status_code, 201)

        call_id = response.data["id"]

        # 4. Customer chooses an available item from the authenticated menu.
        menu = self.client.get(reverse("menu-list"))
        self.assertEqual(menu.status_code, 200)
        dish = next(item for item in menu.data if item["id"] == self.dish.pk)
        self.assertTrue(dish["is_available"])

        response = self.client.post(
            reverse("order-list-create"),
            {
                "table_session_id": session_id,
                "items": [
                    {
                        "menu_item_id": dish["id"],
                        "quantity": 1,
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        order_id = response.data["id"]
        item_id = response.data["items"][0]["id"]

        # 5. Another customer joins the shared session

        self.register_customer("integration_member")

        self.login("integration_member")

        response = self.client.post(
            reverse("table-select"),
            {
                "table_id": self.table.pk,
                "join_code": join_code,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["session_id"],
            session_id,
        )

        # 6. Second customer modifies shared order

        response = self.client.post(
            reverse("order-modifications", args=[order_id]),
            {
                "update_items": [
                    {
                        "order_item_id": item_id,
                        "quantity": 2,
                    }
                ]
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "APPLIED")

        # 7. Waiter resolves call

        self.login("integration_waiter")

        response = self.client.patch(
            reverse("waiter-call-resolve", args=[call_id])
        )

        self.assertEqual(response.status_code, 200)

        # 8. Waiter proposes an order modification

        response = self.client.post(
            reverse("order-modifications", args=[order_id]),
            {
                "update_items": [
                    {
                        "order_item_id": item_id,
                        "quantity": 3,
                    }
                ]
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "PENDING")

        modification_id = response.data["id"]

        # 9. Original customer approves modification

        self.login("integration_customer")

        response = self.client.patch(
            reverse(
                "order-modification-approve",
                args=[order_id, modification_id],
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "APPROVED")

        # 10. Waiter queues order

        self.login("integration_waiter")

        response = self.client.patch(
            reverse("order-queue", args=[order_id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "QUEUED")

        # 11. Chef starts preparation

        self.login("integration_chef")

        response = self.client.patch(
            reverse("order-start-prep", args=[order_id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "IN_PREP")

        self.assertIsNotNone(
            response.data["estimated_ready_at"]
        )

        # 12. Chef updates ETA

        response = self.client.patch(
            reverse("order-eta-update", args=[order_id]),
            {"remaining_minutes": 8},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        # 13. Chef marks order ready

        response = self.client.patch(
            reverse("order-mark-ready", args=[order_id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "READY")

        # 14. Waiter serves order

        self.login("integration_waiter")

        response = self.client.patch(
            reverse("order-serve", args=[order_id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "SERVED")

        # 15. Verify session total

        response = self.client.get(
            reverse("session-summary", args=[session_id])
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            Decimal(response.data["total_amount"]),
            Decimal("75.00"),
        )

        # 16. Waiter confirms payment and closes session

        response = self.client.patch(
            reverse("session-close", args=[session_id]),
            {"payment_confirmed": True},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            TableSession.objects.filter(
                pk=session_id,
                status=TableSession.Status.ACTIVE,
            ).exists()
        )

        # 17. Waiter ends shift

        response = self.client.post(
            reverse("shift-end")
        )

        self.assertEqual(response.status_code, 200)
