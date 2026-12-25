from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.urls import reverse
from rest_framework.test import APITestCase

from menu.models import Category, MenuItem
from restaurant.models import Table, TableSession

from .models import Order, OrderItem
from .selectors import get_orders_for_user
from .serializers import OrderSerializer
from .services import create_order


class OrderTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        cls.customer = user.objects.create_user(username="customer")
        cls.other = user.objects.create_user(username="other")
        cls.waiter = user.objects.create_user(username="waiter", role="WAITER")
        cls.table = Table.objects.create(number=7)
        cls.session = TableSession.objects.create(table=cls.table, assigned_waiter=cls.waiter)
        cls.session.customers.add(cls.customer)
        cls.category = Category.objects.create(name="Lunch")
        cls.dish = MenuItem.objects.create(
            category=cls.category, name="Soup", price=Decimal("4.25"), estimated_prep_minutes=5
        )

    def setUp(self):
        self.client.force_authenticate(self.customer)
        self.url = reverse("order-list-create")
        self.line = {"menu_item_id": self.dish.pk, "quantity": 2, "special_instructions": "Hot"}
        self.payload = {"table_session_id": self.session.pk, "items": [self.line]}

    def post_order(self):
        return self.client.post(self.url, self.payload, format="json")

    def test_routes_and_database_snapshots(self):
        self.assertEqual(self.url, "/api/v1/orders/")
        self.payload.update(table_number=99, customer=self.other.pk, status="READY")
        self.line["unit_price_at_time"] = "0.01"
        response = self.post_order()
        self.assertEqual(response.status_code, 201, response.data)
        order = Order.objects.get()
        self.assertEqual(order.customer, self.customer)
        self.assertEqual(order.table_session, self.session)
        self.assertEqual(order.status, Order.Status.PLACED)
        self.assertEqual(order.items.get().special_instructions, "Hot")
        MenuItem.objects.filter(pk=self.dish.pk).update(price=Decimal("9.00"))
        Table.objects.filter(pk=self.table.pk).update(number=8)
        url = reverse("order-detail", args=[order.pk])
        self.assertEqual(url, f"/api/v1/orders/{order.pk}/")
        detail = self.client.get(url)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data, response.data)
        self.assertEqual(detail.data["table_number"], 7)
        self.assertEqual(detail.data["items"][0]["unit_price_at_time"], "4.25")
        self.assertEqual(detail.data["items"][0]["subtotal"], "8.50")

    def test_empty_and_invalid_items(self):
        for items in ([], [self.line, {"menu_item_id": self.dish.pk + 1}],
                      [dict(self.line, quantity=0)], [dict(self.line, quantity=-1)],
                      [dict(self.line, quantity=1.5)]):
            with self.subTest(items=items):
                self.payload["items"] = items
                self.assertEqual(self.post_order().status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_unavailable_dish_or_category(self):
        MenuItem.objects.update(is_available=False)
        self.assertEqual(self.post_order().status_code, 400)
        MenuItem.objects.update(is_available=True)
        Category.objects.update(is_active=False)
        self.assertEqual(self.post_order().status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_item_insert_failure_rolls_back_order(self):
        with patch.object(OrderItem.objects, "bulk_create", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                create_order(customer=self.customer, **self.payload)
        self.assertFalse(Order.objects.exists())
        self.assertFalse(OrderItem.objects.exists())

    def test_creation_requires_customer_and_active_membership(self):
        self.session.customers.add(self.waiter)
        for user, expected in ((None, 401), (self.waiter, 403), (self.other, 404)):
            with self.subTest(user=user):
                self.client.force_authenticate(user)
                self.assertEqual(self.post_order().status_code, expected)
        self.client.force_authenticate(self.customer)
        TableSession.objects.update(status=TableSession.Status.CLOSED)
        self.assertEqual(self.post_order().status_code, 404)
        self.assertFalse(Order.objects.exists())

    def test_shared_orders_load_in_two_queries(self):

        self.session.customers.add(self.other)

        first_order = create_order(
           customer=self.customer,
           **self.payload,
        )

        first_order.status = Order.Status.SERVED
        first_order.save(update_fields=["status"])

        create_order(
        customer=self.customer,
        **self.payload,
        )

        with self.assertNumQueries(2):

            data = OrderSerializer(
               get_orders_for_user(self.other),
               many=True,
            ).data

        self.assertEqual(len(data), 2)

        self.assertEqual(
            data[0]["items"][0]["menu_item_name"],
            "Soup",
        )

    def test_table_list_serializes_active_session(self):
        response = self.client.get(reverse("table-list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [{
            "id": self.table.pk, "number": 7, "capacity": self.table.capacity,
            "has_active_session": True,
        }])
