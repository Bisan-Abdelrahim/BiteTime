from datetime import timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from menu.models import Category, MenuItem
from orders.models import Order, OrderItem
from restaurant.models import Table, TableSession

from .capacity import calculate_kitchen_capacity
from .models import KitchenStation


User = get_user_model()


class KitchenCapacityTests(TestCase):

    def setUp(self):

        self.customer = User.objects.create_user(
            username="capacity_customer",
            role="CUSTOMER",
        )

        self.table = Table.objects.create(number=80)

        self.session = TableSession.objects.create(
            table=self.table,
        )

        self.grill = KitchenStation.objects.create(
            name="Grill",
            backlog_limit_minutes=15,
        )

        self.category = Category.objects.create(
            name="Test Food",
        )

        self.item = MenuItem.objects.create(
            category=self.category,
            station=self.grill,
            name="Burger",
            price=Decimal("10.00"),
            estimated_prep_minutes=20,
        )

        self.now = timezone.now()

    def create_order(self, status, **kwargs):

        order = Order.objects.create(
            customer=self.customer,
            table_session=self.session,
            table_number=self.table.number,
            status=status,
            **kwargs,
        )

        OrderItem.objects.create(
            order=order,
            menu_item=self.item,
            quantity=1,
            unit_price_at_time=self.item.price,
        )

        return order

    def get_metrics(self, name="Grill"):

        with patch(
            "kitchen.capacity.timezone.now",
            return_value=self.now,
        ):

            results = calculate_kitchen_capacity()

        return next(
            station
            for station in results
            if station["name"] == name
        )

    def test_queued_order_backlog(self):

        self.create_order(Order.Status.QUEUED)

        metrics = self.get_metrics()

        self.assertEqual(metrics["queued"], 1)
        self.assertEqual(metrics["backlog"], 20)
        self.assertTrue(metrics["overloaded"])

    def test_in_prep_remaining_time_and_delay(self):

        self.create_order(
            Order.Status.IN_PREP,
            prep_started_at=self.now - timedelta(minutes=5),
            estimated_ready_at=self.now - timedelta(minutes=2),
        )

        metrics = self.get_metrics()

        self.assertEqual(metrics["in_prep"], 1)
        self.assertEqual(metrics["backlog"], 15)
        self.assertEqual(metrics["average_delay"], 2)
        self.assertFalse(metrics["overloaded"])

    def test_inactive_orders_are_ignored(self):

        for status in [
            Order.Status.PLACED,
            Order.Status.READY,
            Order.Status.SERVED,
            Order.Status.CANCELLED,
        ]:

            self.create_order(status)

        metrics = self.get_metrics()

        self.assertEqual(metrics["backlog"], 0)
        self.assertEqual(metrics["queued"], 0)
        self.assertEqual(metrics["in_prep"], 0)

    def test_unassigned_menu_item(self):

        self.item.station = None
        self.item.save(update_fields=["station"])

        self.create_order(Order.Status.QUEUED)

        metrics = self.get_metrics(
            "Main Kitchen (Unassigned)"
        )

        self.assertEqual(metrics["queued"], 1)
        self.assertEqual(metrics["backlog"], 20)

    def test_management_command_output(self):

        self.create_order(Order.Status.QUEUED)

        output = StringIO()

        call_command(
            "calculate_kitchen_capacity",
            stdout=output,
        )

        self.assertIn("Grill", output.getvalue())
        self.assertIn("OVERLOADED", output.getvalue())