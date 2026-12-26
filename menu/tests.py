from decimal import Decimal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from orders.models import Order
from restaurant.models import Table, TableSession
from .models import Allergen, Category, MenuItem


def image_upload(padding=0):
    data = BytesIO()
    Image.new("RGB", (8, 8), "green").save(data, format="PNG")
    return SimpleUploadedFile("dish.png", data.getvalue() + bytes(padding), "image/png")


class MenuIntegrationTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.customer = users.create_user(username="customer")
        cls.admin = users.create_user(username="admin", role="ADMIN")
        cls.chef = users.create_user(username="chef", role="CHEF")
        cls.category = Category.objects.create(name="Lunch")
        cls.dish = MenuItem.objects.create(
            category=cls.category, name="Soup", price=Decimal("6.50"), estimated_prep_minutes=12
        )
        cls.dish.allergens.add(Allergen.objects.create(name="Milk"))
        cls.menu = reverse("menu-list")
        cls.thumbnail = reverse("menu-thumbnail", args=[cls.dish.pk])
        cls.avatar = reverse("chef-avatar")

    def setUp(self):
        self.media = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(self.settings(MEDIA_ROOT=self.media))

    def login_as(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(user)}")

    def assert_error(self, response, status):
        self.assertEqual(response.status_code, status, response.data)
        self.assertEqual(response.data["status_code"], status)
        self.assertEqual(response.data["request_id"], response["X-Request-ID"])
        self.assertTrue({"detail", "code", "errors"} <= response.data.keys())

    def test_menu_requires_jwt_and_excludes_inactive_categories(self):
        self.assert_error(self.client.get(self.menu), 401)
        self.login_as(self.customer)
        MenuItem.objects.create(
            category=Category.objects.create(name="Old", is_active=False),
            name="Hidden", price=1, estimated_prep_minutes=1,
        )
        response = self.client.get(self.menu)
        self.assertEqual(response.status_code, 200)
        item, = response.data
        self.assertEqual(item["category"]["name"], "Lunch")
        self.assertEqual(item["allergens"][0]["name"], "Milk")
        self.assertEqual(item["price"], "6.50")
        self.assertEqual(item["estimated_prep_minutes"], 12)
        self.assertTrue(item["is_available"])
        self.assertIsNone(item["thumbnail"])

    def test_availability_controls_order_creation(self):
        self.login_as(self.customer)
        session = TableSession.objects.create(table=Table.objects.create(number=10))
        session.customers.add(self.customer)
        MenuItem.objects.filter(pk=self.dish.pk).update(is_available=False)
        item, = self.client.get(self.menu).data
        self.assertFalse(item["is_available"])
        payload = {"table_session_id": session.pk, "items": [{"menu_item_id": item["id"]}]}
        url = reverse("order-list-create")
        self.assert_error(self.client.post(url, payload, format="json"), 400)
        self.assertFalse(Order.objects.exists())
        MenuItem.objects.filter(pk=self.dish.pk).update(is_available=True)
        response = self.client.post(url, payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["items"][0]["unit_price_at_time"], item["price"])

    def test_admin_thumbnail_and_chef_avatar_stored_locally(self):
        for user, url, field, obj, folder in (
            (self.admin, self.thumbnail, "thumbnail", self.dish, "menu/thumbnails"),
            (self.chef, self.avatar, "avatar", self.chef, "users/avatars"),
        ):
            self.login_as(user)
            response = self.client.patch(url, {field: image_upload()}, format="multipart")
            self.assertEqual(response.status_code, 200, response.data)
            obj.refresh_from_db()
            stored = getattr(obj, field)
            self.assertEqual(Path(stored.path).parent, self.media / folder)
            self.assertEqual(response.data[field], f"http://testserver{stored.url}")
            with Image.open(stored.path) as image:
                image.verify()
        self.login_as(self.customer)
        self.assertTrue(self.client.get(self.menu).data[0]["thumbnail"].endswith(self.dish.thumbnail.url))
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.avatar)

    def test_invalid_uploads_do_not_write_files(self):
        for user, url, field in (
            (self.admin, self.thumbnail, "thumbnail"), (self.chef, self.avatar, "avatar")
        ):
            self.login_as(user)
            for data in (
                {},
                {field: SimpleUploadedFile("fake.png", b"invalid", "image/png")},
                {field: image_upload(5 * 1024 * 1024)},
            ):
                response = self.client.patch(url, data, format="multipart")
                self.assert_error(response, 400)
                self.assertIn(field, response.data["errors"])
            self.assert_error(self.client.patch(url, {field: "text"}, format="json"), 415)
        self.assertFalse(list(self.media.iterdir()))

    def test_uploads_require_correct_role(self):
        for url, field, wrong_role in (
            (self.avatar, "avatar", self.admin), (self.thumbnail, "thumbnail", self.chef)
        ):
            for user in (None, self.customer, wrong_role):
                self.client.credentials()
                if user:
                    self.login_as(user)
                response = self.client.patch(url, {field: image_upload()}, format="multipart")
                self.assert_error(response, 403 if user else 401)
        self.assertFalse(list(self.media.iterdir()))
