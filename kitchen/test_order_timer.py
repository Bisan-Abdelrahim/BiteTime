from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from orders.models import Order
from restaurant.models import Table, TableSession

from .tasks import check_ready_orders


User = get_user_model()


class OrderTimerTests(TestCase):

    def setUp(self):

        self.customer = User.objects.create_user(
            username="timer_customer",
            role="CUSTOMER",
        )

        self.table = Table.objects.create(number=50)

        self.session = TableSession.objects.create(
            table=self.table,
        )

        self.session.customers.add(self.customer)

        self.now = timezone.now()

    def create_order(self, status, estimated_ready_at):

        return Order.objects.create(
            customer=self.customer,
            table_session=self.session,
            table_number=self.table.number,
            status=status,
            estimated_ready_at=estimated_ready_at,
        )

    def test_expired_order_becomes_ready(self):

        order = self.create_order(
            Order.Status.IN_PREP,
            self.now - timedelta(minutes=1),
        )

        self.assertEqual(check_ready_orders(), 1)

        order.refresh_from_db()

        self.assertEqual(order.status, Order.Status.READY)
        self.assertIsNone(order.completed_at)

    def test_order_before_eta_stays_in_prep(self):

        order = self.create_order(
            Order.Status.IN_PREP,
            self.now + timedelta(minutes=10),
        )

        self.assertEqual(check_ready_orders(), 0)

        order.refresh_from_db()

        self.assertEqual(order.status, Order.Status.IN_PREP)

    def test_order_without_eta_is_ignored(self):

        order = self.create_order(
            Order.Status.IN_PREP,
            None,
        )

        self.assertEqual(check_ready_orders(), 0)

        order.refresh_from_db()

        self.assertEqual(order.status, Order.Status.IN_PREP)

    def test_other_statuses_are_ignored(self):

        for status in [
            Order.Status.PLACED,
            Order.Status.QUEUED,
            Order.Status.READY,
            Order.Status.SERVED,
            Order.Status.CANCELLED,
        ]:
            with self.subTest(status=status):

                order = self.create_order(
                    status,
                    self.now - timedelta(minutes=1),
                )

                self.assertEqual(check_ready_orders(), 0)

                order.refresh_from_db()

                self.assertEqual(order.status, status)

    def test_repeated_execution_does_not_update_twice(self):

        self.create_order(
            Order.Status.IN_PREP,
            self.now - timedelta(minutes=1),
        )

        self.assertEqual(check_ready_orders(), 1)
        self.assertEqual(check_ready_orders(), 0)

    def test_closed_session_is_ignored(self):

        order = self.create_order(
            Order.Status.IN_PREP,
            self.now - timedelta(minutes=1),
        )

        self.session.status = TableSession.Status.CLOSED
        self.session.save(update_fields=["status"])

        self.assertEqual(check_ready_orders(), 0)

        order.refresh_from_db()

        self.assertEqual(order.status, Order.Status.IN_PREP)