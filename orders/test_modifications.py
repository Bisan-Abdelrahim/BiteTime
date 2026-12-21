from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from menu.models import Category, MenuItem
from restaurant.models import Table, TableSession

from .models import Order, OrderItem, OrderModification


User = get_user_model()


class OrderModificationTests(APITestCase):

    def setUp(self):

        self.customer = User.objects.create_user(
            username="mod_customer",
            role="CUSTOMER",
        )

        self.waiter = User.objects.create_user(
            username="mod_waiter",
            role="WAITER",
        )

        self.other_customer = User.objects.create_user(
            username="mod_other_customer",
            role="CUSTOMER",
        )

        self.table = Table.objects.create(
            number=20,
            capacity=4,
        )

        self.session = TableSession.objects.create(
            table=self.table,
            assigned_waiter=self.waiter,
        )

        self.session.customers.add(self.customer)

        category = Category.objects.create(
            name="Test Food",
        )

        self.menu_item = MenuItem.objects.create(
            category=category,
            name="Burger",
            price=Decimal("25.00"),
            estimated_prep_minutes=10,
        )

        self.order = Order.objects.create(
            customer=self.customer,
            table_session=self.session,
            table_number=self.table.number,
        )

        self.item = OrderItem.objects.create(
            order=self.order,
            menu_item=self.menu_item,
            quantity=1,
            unit_price_at_time=Decimal("25.00"),
        )

        self.url = (
            f"/api/v1/orders/{self.order.id}/modifications/"
        )

    def update_payload(self, quantity=3):

        return {
            "update_items": [
                {
                    "order_item_id": self.item.id,
                    "quantity": quantity,
                }
            ]
        }

    def test_customer_modification_applied_directly(self):

        self.client.force_authenticate(self.customer)

        response = self.client.post(
            self.url,
            self.update_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "APPLIED")

        self.item.refresh_from_db()

        self.assertEqual(self.item.quantity, 3)

    def test_waiter_modification_requires_approval(self):

        self.client.force_authenticate(self.waiter)

        response = self.client.post(
            self.url,
            self.update_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "PENDING")

        self.item.refresh_from_db()

        self.assertEqual(self.item.quantity, 1)

    def test_customer_approves_waiter_modification(self):

        self.client.force_authenticate(self.waiter)

        response = self.client.post(
            self.url,
            self.update_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        modification_id = response.data["id"]

        self.client.force_authenticate(self.customer)

        response = self.client.patch(
            f"{self.url}{modification_id}/approve/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "APPROVED")

        self.item.refresh_from_db()

        self.assertEqual(self.item.quantity, 3)

    def test_customer_rejects_waiter_modification(self):

        self.client.force_authenticate(self.waiter)

        response = self.client.post(
            self.url,
            self.update_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        modification_id = response.data["id"]

        self.client.force_authenticate(self.customer)

        response = self.client.patch(
            f"{self.url}{modification_id}/reject/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "REJECTED")

        self.item.refresh_from_db()

        self.assertEqual(self.item.quantity, 1)

    def test_unauthorized_customer_cannot_modify(self):

        self.client.force_authenticate(self.other_customer)

        response = self.client.post(
            self.url,
            self.update_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_cannot_modify_queued_order(self):

        self.order.status = Order.Status.QUEUED
        self.order.save(update_fields=["status"])

        self.client.force_authenticate(self.customer)

        response = self.client.post(
            self.url,
            self.update_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 409)

    def test_cannot_remove_all_items(self):

        self.client.force_authenticate(self.customer)

        response = self.client.post(
            self.url,
            {"remove_item_ids": [self.item.id]},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        self.assertTrue(
            OrderItem.objects.filter(pk=self.item.id).exists()
        )

    def test_pending_modification_blocks_new_changes(self):

        self.client.force_authenticate(self.waiter)

        response = self.client.post(
            self.url,
            self.update_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        self.client.force_authenticate(self.customer)

        response = self.client.post(
            self.url,
            self.update_payload(quantity=5),
            format="json",
        )

        self.assertEqual(response.status_code, 409)

    def test_existing_item_price_is_preserved(self):

        self.menu_item.price = Decimal("35.00")
        self.menu_item.save(update_fields=["price"])

        self.client.force_authenticate(self.customer)

        response = self.client.post(
            self.url,
            self.update_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        self.item.refresh_from_db()

        self.assertEqual(
            self.item.unit_price_at_time,
            Decimal("25.00"),
        )

    def test_add_item_uses_database_price(self):

        self.client.force_authenticate(self.customer)

        response = self.client.post(
            self.url,
            {
                "add_items": [
                    {
                        "menu_item_id": self.menu_item.id,
                        "quantity": 2,
                        "unit_price_at_time": "0.01",
                    }
                ]
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        added_item = (
            self.order.items.exclude(pk=self.item.id).get()
        )

        self.assertEqual(
            added_item.unit_price_at_time,
            Decimal("25.00"),
        )