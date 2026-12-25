import json
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework.test import APITestCase

from menu.models import Category, MenuItem
from restaurant.models import Table, TableSession

from orders.services import create_order


User = get_user_model()


class ErrorLoggingTests(APITestCase):

    @classmethod
    def setUpTestData(cls):

        cls.customer = User.objects.create_user(
            username="audit_customer",
            role="CUSTOMER",
        )

        cls.waiter = User.objects.create_user(
            username="audit_waiter",
            role="WAITER",
        )

        cls.outsider = User.objects.create_user(
            username="audit_outsider",
            role="CUSTOMER",
        )

        cls.table = Table.objects.create(number=50)

        cls.session = TableSession.objects.create(
            table=cls.table,
            assigned_waiter=cls.waiter,
        )

        cls.session.customers.add(cls.customer)

        category = Category.objects.create(
            name="Audit Food",
        )

        cls.dish = MenuItem.objects.create(
            category=category,
            name="Pizza",
            price=Decimal("25.00"),
            estimated_prep_minutes=15,
        )

        cls.payload = {
            "table_session_id": cls.session.pk,
            "items": [
                {
                    "menu_item_id": cls.dish.pk,
                    "quantity": 1,
                }
            ],
        }

    def assert_error(self, response, status_code, code):

        self.assertEqual(response.status_code, status_code)

        self.assertEqual(
            response.data["status_code"],
            status_code,
        )

        self.assertEqual(response.data["code"], code)

        self.assertIn("detail", response.data)
        self.assertIn("errors", response.data)

        self.assertEqual(
            response.data["request_id"],
            response["X-Request-ID"],
        )

    def test_authentication_error_format(self):

        response = self.client.get(
            reverse("order-list-create")
        )

        self.assert_error(
            response,
            401,
            "not_authenticated",
        )

    def test_validation_error_format(self):

        self.client.force_authenticate(self.customer)

        response = self.client.post(
            reverse("order-list-create"),
            {},
            format="json",
        )

        self.assert_error(
            response,
            400,
            "validation_error",
        )

        self.assertIn(
            "table_session_id",
            response.data["errors"],
        )

    def test_permission_error_format(self):

        self.client.force_authenticate(self.waiter)

        response = self.client.post(
            reverse("order-list-create"),
            self.payload,
            format="json",
        )

        self.assert_error(
            response,
            403,
            "permission_denied",
        )

    def test_custom_conflict_error_format(self):

        order = create_order(
            customer=self.customer,
            **self.payload,
        )

        self.client.force_authenticate(self.customer)

        response = self.client.post(
            reverse("order-list-create"),
            self.payload,
            format="json",
        )

        self.assert_error(
            response,
            409,
            "active_order_exists",
        )

        self.assertEqual(
            str(response.data["order_id"]),
            str(order.pk),
        )

    def test_order_creation_and_transition_logging(self):

        self.client.force_authenticate(self.customer)

        with self.assertLogs(
            "bitetime.audit",
            level="INFO",
        ) as logs:

            response = self.client.post(
                reverse("order-list-create"),
                self.payload,
                format="json",
            )

        self.assertEqual(response.status_code, 201)

        records = [
            json.loads(record.getMessage())
            for record in logs.records
        ]

        self.assertEqual(
            records[0]["event"],
            "request_received",
        )

        self.assertEqual(
            records[-1]["operation"],
            "order_created",
        )

        self.assertEqual(
            records[0]["request_id"],
            records[-1]["request_id"],
        )

        self.assertGreaterEqual(
            records[-1]["duration_ms"],
            0,
        )

        order_id = response.data["id"]

        self.client.force_authenticate(self.waiter)

        with self.assertLogs(
            "bitetime.audit",
            level="INFO",
        ) as logs:

            response = self.client.patch(
                reverse("order-queue", args=[order_id])
            )

        self.assertEqual(response.status_code, 200)

        record = json.loads(
            logs.records[-1].getMessage()
        )

        self.assertEqual(
            record["operation"],
            "order_queued",
        )

        self.assertEqual(
            record["order_status"],
            "QUEUED",
        )

    def test_sensitive_data_not_logged(self):

        self.client.force_authenticate(self.outsider)

        wrong_code = "Wrong12345"

        if wrong_code == self.session.join_code:
            wrong_code = "Other12345"

        with self.assertLogs(
            "bitetime.audit",
            level="INFO",
        ) as logs:

            response = self.client.post(
                reverse("table-select"),
                {
                    "table_id": self.table.pk,
                    "join_code": wrong_code,
                },
                format="json",
            )

        self.assertEqual(response.status_code, 403)

        output = " ".join(logs.output)

        self.assertNotIn(wrong_code, output)
        self.assertNotIn(self.session.join_code, output)

    def test_unexpected_error_is_hidden(self):

        self.client.force_authenticate(self.customer)

        with self.assertLogs(
            "bitetime.audit",
            level="INFO",
        ) as logs:

            with patch(
                "orders.views.create_order",
                side_effect=RuntimeError("Private internal details"),
            ):

                response = self.client.post(
                    reverse("order-list-create"),
                    self.payload,
                    format="json",
                )

        self.assert_error(
            response,
            500,
            "internal_server_error",
        )

        self.assertNotIn(
            "Private internal details",
            str(response.data),
        )

        self.assertNotIn(
            "Private internal details",
            str(logs.output),
        )

        self.assertIn(
            "unhandled_exception",
            str(logs.output),
        )