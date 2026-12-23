from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.utils import timezone

from rest_framework.test import APITestCase

from menu.models import Category, MenuItem
from restaurant.models import Table, TableSession

from .models import Order, OrderItem, OrderModification


User = get_user_model()


class OrderWorkflowTests(APITestCase):

    def setUp(self):

        self.customer = User.objects.create_user(
            username="workflow_customer",
            role="CUSTOMER",
        )

        self.waiter = User.objects.create_user(
            username="workflow_waiter",
            role="WAITER",
        )

        self.other_waiter = User.objects.create_user(
            username="workflow_other_waiter",
            role="WAITER",
        )

        self.chef = User.objects.create_user(
            username="workflow_chef",
            role="CHEF",
        )

        self.table = Table.objects.create(
            number=30,
            capacity=4,
        )

        self.session = TableSession.objects.create(
            table=self.table,
            assigned_waiter=self.waiter,
        )

        self.session.customers.add(self.customer)

        self.category = Category.objects.create(
            name="Kitchen Test Food",
        )

        self.menu_item = MenuItem.objects.create(
            category=self.category,
            name="Burger",
            price=Decimal("25.00"),
            estimated_prep_minutes=15,
        )

        self.order = self.create_order()

    def create_order(self, status=Order.Status.PLACED):

        order = Order.objects.create(
            customer=self.customer,
            table_session=self.session,
            table_number=self.table.number,
            status=status,
        )

        OrderItem.objects.create(
            order=order,
            menu_item=self.menu_item,
            quantity=1,
            unit_price_at_time=self.menu_item.price,
        )

        return order

    def transition(self, user, action):

        self.client.force_authenticate(user)

        return self.client.patch(
            f"/api/v1/orders/{self.order.id}/{action}/"
        )

    def test_complete_order_workflow(self):

        response = self.transition(self.waiter, "queue")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "QUEUED")

        response = self.transition(self.chef, "start-prep")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "IN_PREP")

        response = self.transition(self.chef, "mark-ready")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "READY")

        response = self.transition(self.waiter, "serve")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "SERVED")

        self.order.refresh_from_db()

        self.assertIsNotNone(self.order.prep_started_at)
        self.assertIsNotNone(self.order.estimated_ready_at)
        self.assertIsNotNone(self.order.completed_at)

    def test_cannot_skip_order_states(self):

        response = self.transition(self.chef, "mark-ready")

        self.assertEqual(response.status_code, 409)

        self.order.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.Status.PLACED,
        )

    def test_customer_cannot_queue_order(self):

        response = self.transition(self.customer, "queue")

        self.assertEqual(response.status_code, 403)

    def test_other_waiter_cannot_queue_order(self):

        response = self.transition(self.other_waiter, "queue")

        self.assertEqual(response.status_code, 404)

    def test_waiter_cannot_start_preparation(self):

        self.transition(self.waiter, "queue")

        response = self.transition(
            self.waiter,
            "start-prep",
        )

        self.assertEqual(response.status_code, 403)

    def test_pending_modification_blocks_queue(self):

        OrderModification.objects.create(
            order=self.order,
            requested_by=self.waiter,
            changes={"add_items": []},
            status=OrderModification.Status.PENDING,
        )

        response = self.transition(self.waiter, "queue")

        self.assertEqual(response.status_code, 409)

    def test_duplicate_transition_is_rejected(self):

        response = self.transition(self.waiter, "queue")

        self.assertEqual(response.status_code, 200)

        response = self.transition(self.waiter, "queue")

        self.assertEqual(response.status_code, 409)

    def test_dynamic_preparation_estimation(self):

        long_item = MenuItem.objects.create(
            category=self.category,
            name="Pizza",
            price=Decimal("40.00"),
            estimated_prep_minutes=20,
        )

        OrderItem.objects.create(
            order=self.order,
            menu_item=long_item,
            quantity=1,
            unit_price_at_time=long_item.price,
        )

        self.create_order(status=Order.Status.QUEUED)

        now = timezone.now().replace(microsecond=0)

        active_order = self.create_order(
            status=Order.Status.IN_PREP
        )

        active_order.prep_started_at = now - timedelta(
            minutes=5
        )

        active_order.save(
            update_fields=["prep_started_at"]
        )

        self.transition(self.waiter, "queue")

        with patch(
            "orders.workflow_services.timezone.now",
            return_value=now,
        ):
            response = self.transition(
                self.chef,
                "start-prep",
            )

        self.assertEqual(response.status_code, 200)

        self.order.refresh_from_db()

        expected_ready_at = now + timedelta(minutes=45)

        self.assertEqual(
            self.order.estimated_ready_at,
            expected_ready_at,
        )