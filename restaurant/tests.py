import logging

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework.test import APITestCase

from orders.models import Order
from staff.models import WaiterShift

from .models import Table, TableSession


class TableJoiningTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.first = users.create_user(username="first")
        cls.second = users.create_user(username="second")
        cls.waiter = users.create_user(username="waiter", role="WAITER")
        WaiterShift.objects.create(waiter=cls.waiter)
        cls.table = Table.objects.create(number=5)

    def select(self, customer, **extra):
        self.client.force_authenticate(customer)
        return self.client.post(
            reverse("table-select"), {"table_id": self.table.pk, **extra}, format="json"
        )

    def test_first_customer_creates_session_and_can_return(self):
        response = self.select(self.first)
        self.assertEqual(response.status_code, 201)
        session = TableSession.objects.get()
        self.assertRegex(session.join_code, r"^[A-Za-z0-9]{10}$")
        self.assertEqual(response.data["join_code"], session.join_code)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(session.assigned_waiter, self.waiter)
        self.assertTrue(session.customers.contains(self.first))
        repeat = self.select(self.first)
        self.assertEqual(repeat.status_code, 200)
        self.assertEqual(repeat.data["join_code"], session.join_code)
        self.assertEqual(TableSession.objects.count(), 1)

    def test_only_verified_members_see_shared_orders(self):
        code = self.select(self.first).data["join_code"]
        session = TableSession.objects.get()
        order = Order.objects.create(
            table_session=session, customer=self.first, table_number=self.table.number
        )
        url = reverse("order-detail", args=[order.pk])
        wrong = "A" * 10 if code != "A" * 10 else "B" * 10
        for data, expected in (({}, 409), ({"join_code": wrong}, 403),
                               ({"join_code": "é"}, 403)):
            denied = self.select(self.second, **data)
            self.assertEqual(denied.status_code, expected)
            self.assertNotIn("join_code", denied.data)
            self.assertNotIn(code, denied.content.decode())
            self.assertNotIn(wrong, denied.content.decode())
            self.assertFalse(session.customers.contains(self.second))
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.get(reverse("order-list-create")).data, [])
        joined = self.select(self.second, join_code=code)
        self.assertEqual(joined.status_code, 200)
        self.assertEqual(joined.data["session_id"], session.pk)
        self.assertEqual(joined.data["join_code"], code)
        self.assertTrue(session.customers.contains(self.second))
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.select(self.second).status_code, 200)

    def test_no_waiter_prevents_join(self):
        session = TableSession.objects.create(table=self.table)
        response = self.select(self.second, join_code=session.join_code)
        self.assertEqual(response.status_code, 409)
        self.assertNotIn(session.join_code, response.content.decode())
        self.assertFalse(session.customers.exists())

    def test_listing_and_sql_logs_omit_codes(self):
        with self.assertLogs("django.db.backends", level=logging.DEBUG) as logs:
            with CaptureQueriesContext(connection):
                code = self.select(self.first).data["join_code"]
        self.assertNotIn(code, str(logs.output))
        self.client.force_authenticate(self.second)
        listing = self.client.get(reverse("table-list"))
        self.assertEqual(listing.status_code, 200)
        self.assertTrue(listing.data[0]["has_active_session"])
        self.assertNotIn("join_code", listing.data[0])
        self.assertNotIn(code, listing.content.decode())


class JoinCodeMigrationTests(TransactionTestCase):
    def test_backfills_active_and_closed_sessions(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        previous = [("restaurant", "0004_waitercall")]
        try:
            executor.migrate(previous)
            apps = executor.loader.project_state(previous).apps
            table = apps.get_model("restaurant", "Table").objects.create(number=1)
            sessions = apps.get_model("restaurant", "TableSession").objects
            sessions.create(table=table, status="CLOSED")
            sessions.create(table=table, status="ACTIVE")
        finally:
            MigrationExecutor(connection).migrate(latest)
        codes = set(TableSession.objects.values_list("join_code", flat=True))
        self.assertEqual(len(codes), 2)
        for code in codes:
            self.assertRegex(code, r"^[A-Za-z0-9]{10}$")
