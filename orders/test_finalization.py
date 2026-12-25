from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from rest_framework.test import APITestCase

from menu.models import Category, MenuItem
from restaurant.models import Table, TableSession, WaiterCall

from .models import Order, OrderItem, OrderModification
from .services import create_order


User = get_user_model()


class FinalizationTests(APITestCase):

    def setUp(self):

        self.customer = User.objects.create_user(
            username="final_customer",
            role="CUSTOMER",
        )

        self.member = User.objects.create_user(
            username="final_member",
            role="CUSTOMER",
        )

        self.outsider = User.objects.create_user(
            username="final_outsider",
            role="CUSTOMER",
        )

        self.waiter = User.objects.create_user(
            username="final_waiter",
            role="WAITER",
        )

        self.other_waiter = User.objects.create_user(
            username="final_other_waiter",
            role="WAITER",
        )

        self.chef = User.objects.create_user(
            username="final_chef",
            role="CHEF",
        )

        self.table = Table.objects.create(number=40)

        self.session = TableSession.objects.create(
            table=self.table,
            assigned_waiter=self.waiter,
        )

        self.session.customers.add(
            self.customer,
            self.member,
        )

        category = Category.objects.create(
            name="Finalization Food",
        )

        self.dish = MenuItem.objects.create(
            category=category,
            name="Pasta",
            price=Decimal("30.00"),
            estimated_prep_minutes=15,
        )

        self.payload = {
            "table_session_id": self.session.pk,
            "items": [
                {
                    "menu_item_id": self.dish.pk,
                    "quantity": 2,
                }
            ],
        }

        self.order = create_order(
            customer=self.customer,
            **self.payload,
        )

    def test_cancel_placed_order(self):

        modification = OrderModification.objects.create(
            order=self.order,
            requested_by=self.waiter,
            changes={"add_items": []},
            status=OrderModification.Status.PENDING,
        )

        self.client.force_authenticate(self.waiter)

        response = self.client.patch(
            reverse("order-cancel", args=[self.order.pk])
        )

        self.assertEqual(response.status_code, 200)

        self.order.refresh_from_db()
        modification.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.Status.CANCELLED,
        )

        self.assertIsNotNone(self.order.completed_at)

        self.assertEqual(
            modification.status,
            OrderModification.Status.REJECTED,
        )

    def test_cancel_queued_order(self):

        self.order.status = Order.Status.QUEUED
        self.order.save(update_fields=["status"])

        self.client.force_authenticate(self.waiter)

        response = self.client.patch(
            reverse("order-cancel", args=[self.order.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "CANCELLED")

    def test_cannot_cancel_order_in_preparation(self):

        self.order.status = Order.Status.IN_PREP
        self.order.save(update_fields=["status"])

        self.client.force_authenticate(self.waiter)

        response = self.client.patch(
            reverse("order-cancel", args=[self.order.pk])
        )

        self.assertEqual(response.status_code, 409)

    def test_cancellation_permissions(self):

        url = reverse(
            "order-cancel",
            args=[self.order.pk],
        )

        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.patch(url).status_code, 403)

        self.client.force_authenticate(self.other_waiter)
        self.assertEqual(self.client.patch(url).status_code, 404)

    def test_chef_can_update_eta(self):

        self.order.status = Order.Status.IN_PREP
        self.order.save(update_fields=["status"])

        self.client.force_authenticate(self.chef)

        now = timezone.now()

        with patch(
            "orders.eta_services.timezone.now",
            return_value=now,
        ):
            response = self.client.patch(
                reverse("order-eta-update", args=[self.order.pk]),
                {"remaining_minutes": 20},
                format="json",
            )

        self.assertEqual(response.status_code, 200)

        self.order.refresh_from_db()

        self.assertEqual(
            self.order.estimated_ready_at,
            now + timedelta(minutes=20),
        )

    def test_eta_restrictions(self):

        url = reverse(
            "order-eta-update",
            args=[self.order.pk],
        )

        self.client.force_authenticate(self.chef)

        response = self.client.patch(
            url,
            {"remaining_minutes": 15},
            format="json",
        )

        self.assertEqual(response.status_code, 409)

        self.order.status = Order.Status.IN_PREP
        self.order.save(update_fields=["status"])

        response = self.client.patch(
            url,
            {"remaining_minutes": -5},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        self.client.force_authenticate(self.waiter)

        response = self.client.patch(
            url,
            {"remaining_minutes": 15},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_cannot_create_duplicate_shared_order(self):

        self.client.force_authenticate(self.member)

        response = self.client.post(
            reverse("order-list-create"),
            self.payload,
            format="json",
        )

        self.assertEqual(response.status_code, 409)

        self.assertEqual(
            str(response.data["order_id"]),
            str(self.order.pk),
        )

        self.assertEqual(
            Order.objects.filter(
                table_session=self.session
            ).count(),
            1,
        )

        self.order.status = Order.Status.SERVED
        self.order.save(update_fields=["status"])

        response = self.client.post(
            reverse("order-list-create"),
            self.payload,
            format="json",
        )

        self.assertEqual(response.status_code, 201)

    def test_shared_session_summary(self):

        cancelled_order = Order.objects.create(
            customer=self.customer,
            table_session=self.session,
            table_number=self.table.number,
            status=Order.Status.CANCELLED,
        )

        OrderItem.objects.create(
            order=cancelled_order,
            menu_item=self.dish,
            quantity=1,
            unit_price_at_time=self.dish.price,
        )

        url = reverse(
            "session-summary",
            args=[self.session.pk],
        )

        self.client.force_authenticate(self.member)

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            Decimal(response.data["total_amount"]),
            Decimal("60.00"),
        )

        self.assertEqual(len(response.data["orders"]), 2)

        self.client.force_authenticate(self.outsider)

        self.assertEqual(self.client.get(url).status_code, 404)

    def test_session_closure_requirements(self):

        self.client.force_authenticate(self.waiter)

        url = reverse(
            "session-close",
            args=[self.session.pk],
        )

        response = self.client.patch(
            url,
            {"payment_confirmed": False},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        response = self.client.patch(
            url,
            {"payment_confirmed": True},
            format="json",
        )

        self.assertEqual(response.status_code, 409)

        self.order.status = Order.Status.SERVED
        self.order.save(update_fields=["status"])

        call = WaiterCall.objects.create(
            table_session=self.session,
            requested_by=self.customer,
        )

        response = self.client.patch(
            url,
            {"payment_confirmed": True},
            format="json",
        )

        self.assertEqual(response.status_code, 409)

        call.status = WaiterCall.Status.RESOLVED
        call.resolved_at = timezone.now()
        call.save(update_fields=["status", "resolved_at"])

        response = self.client.patch(
            url,
            {"payment_confirmed": True},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.session.refresh_from_db()

        self.assertEqual(
            self.session.status,
            TableSession.Status.CLOSED,
        )

        self.assertIsNotNone(self.session.closed_at)
        self.assertEqual(self.session.closed_by, self.waiter)

    def test_session_closure_permissions(self):

        url = reverse(
            "session-close",
            args=[self.session.pk],
        )

        payload = {"payment_confirmed": True}

        self.client.force_authenticate(self.customer)

        response = self.client.patch(
            url,
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 403)

        self.client.force_authenticate(self.other_waiter)

        response = self.client.patch(
            url,
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 404)