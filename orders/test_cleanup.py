from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from restaurant.models import Table, TableSession

from .models import Order
from .tasks import archive_completed_orders


User = get_user_model()


class DailyCleanupTests(TestCase):

    def setUp(self):

        self.customer = User.objects.create_user(
            username="cleanup_customer",
            role="CUSTOMER",
        )

        self.table = Table.objects.create(number=70)

        self.session = TableSession.objects.create(
            table=self.table,
        )

        self.session.customers.add(self.customer)

        self.now = timezone.now()

    def create_order(self, status, completed_at=None):

        return Order.objects.create(
            customer=self.customer,
            table_session=self.session,
            table_number=self.table.number,
            status=status,
            completed_at=completed_at,
        )

    def test_completed_orders_are_archived(self):

        for status in [
            Order.Status.SERVED,
            Order.Status.CANCELLED,
        ]:

            order = self.create_order(
                status,
                self.now - timedelta(hours=1),
            )

            self.assertEqual(archive_completed_orders(), 1)

            order.refresh_from_db()

            self.assertIsNotNone(order.archived_at)
            self.assertEqual(order.status, status)

    def test_active_orders_are_not_archived(self):

        for status in [
            Order.Status.PLACED,
            Order.Status.QUEUED,
            Order.Status.IN_PREP,
            Order.Status.READY,
        ]:

            order = self.create_order(status)

            self.assertEqual(archive_completed_orders(), 0)

            order.refresh_from_db()

            self.assertIsNone(order.archived_at)

    def test_order_without_completion_time_is_ignored(self):

        order = self.create_order(Order.Status.SERVED)

        self.assertEqual(archive_completed_orders(), 0)

        order.refresh_from_db()

        self.assertIsNone(order.archived_at)

    def test_repeated_cleanup_preserves_archive_time(self):

        order = self.create_order(
            Order.Status.SERVED,
            self.now - timedelta(hours=1),
        )

        self.assertEqual(archive_completed_orders(), 1)

        order.refresh_from_db()
        original_archive_time = order.archived_at

        self.assertEqual(archive_completed_orders(), 0)

        order.refresh_from_db()

        self.assertEqual(
            order.archived_at,
            original_archive_time,
        )