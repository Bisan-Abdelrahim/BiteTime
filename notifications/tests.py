from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from orders.models import Order
from orders.workflow_services import (
    transition_order,
    mark_order_ready_automatically,
    InvalidOrderTransition,
)
from restaurant.models import Table, TableSession

from .services import schedule_order_notification
from .tasks import send_order_notification


User = get_user_model()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
)
class NotificationTests(TestCase):

    def setUp(self):

        self.customer = User.objects.create_user(
            username="notification_customer",
            email="customer@example.com",
            role="CUSTOMER",
        )

        self.chef = User.objects.create_user(
            username="notification_chef",
            role="CHEF",
        )

        self.table = Table.objects.create(number=60)

        self.session = TableSession.objects.create(
            table=self.table,
        )

        self.session.customers.add(self.customer)

        self.order = Order.objects.create(
            customer=self.customer,
            table_session=self.session,
            table_number=self.table.number,
            status=Order.Status.QUEUED,
        )

    @patch("notifications.services.send_order_notification.delay")
    def test_start_prep_notification(self, mocked_delay):

        with self.captureOnCommitCallbacks(execute=True):

            transition_order(
                user=self.chef,
                order_id=self.order.pk,
                action="start-prep",
            )

        mocked_delay.assert_called_once_with(
            self.order.pk,
            Order.Status.IN_PREP,
        )

    @patch("notifications.services.send_order_notification.delay")
    def test_manual_ready_notification(self, mocked_delay):

        self.order.status = Order.Status.IN_PREP
        self.order.save(update_fields=["status"])

        with self.captureOnCommitCallbacks(execute=True):

            transition_order(
                user=self.chef,
                order_id=self.order.pk,
                action="mark-ready",
            )

        mocked_delay.assert_called_once_with(
            self.order.pk,
            Order.Status.READY,
        )

    @patch("notifications.services.send_order_notification.delay")
    def test_automatic_ready_notification(self, mocked_delay):

        self.order.status = Order.Status.IN_PREP

        self.order.estimated_ready_at = (
            timezone.now() - timedelta(minutes=1)
        )

        self.order.save()

        with self.captureOnCommitCallbacks(execute=True):

            mark_order_ready_automatically(
                order_id=self.order.pk,
            )

            mark_order_ready_automatically(
                order_id=self.order.pk,
            )

        mocked_delay.assert_called_once_with(
            self.order.pk,
            Order.Status.READY,
        )

    @patch("notifications.services.send_order_notification.delay")
    def test_rollback_does_not_send_notification(self, mocked_delay):

        with self.captureOnCommitCallbacks(execute=True):

            with self.assertRaises(RuntimeError):

                with transaction.atomic():

                    schedule_order_notification(
                        order_id=self.order.pk,
                        status=Order.Status.READY,
                    )

                    raise RuntimeError("Rollback")

        mocked_delay.assert_not_called()

    @patch("notifications.services.send_order_notification.delay")
    def test_invalid_transition_does_not_notify(self, mocked_delay):

        with self.captureOnCommitCallbacks(execute=True):

            with self.assertRaises(InvalidOrderTransition):

                transition_order(
                    user=self.chef,
                    order_id=self.order.pk,
                    action="mark-ready",
                )

        mocked_delay.assert_not_called()

    def test_email_delivery(self):

        for status in [
            Order.Status.IN_PREP,
            Order.Status.READY,
        ]:

            self.assertTrue(
                send_order_notification(
                    self.order.pk,
                    status,
                )
            )

        self.assertEqual(len(mail.outbox), 2)

        self.assertEqual(
            mail.outbox[0].to,
            [self.customer.email],
        )

        self.assertEqual(
            mail.outbox[1].subject,
            "Your order is ready!",
        )

    def test_customer_without_email(self):

        self.customer.email = ""
        self.customer.save(update_fields=["email"])

        self.assertFalse(
            send_order_notification(
                self.order.pk,
                Order.Status.READY,
            )
        )