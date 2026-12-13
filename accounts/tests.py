
from types import SimpleNamespace

from django.test import SimpleTestCase

from .permissions import (
    IsAdmin,
    IsChef,
    IsCustomer,
    IsStaffMember,
    IsWaiter,
)


class RolePermissionTests(SimpleTestCase):

    def make_request(self, role, authenticated=True):
        user = SimpleNamespace(
            is_authenticated=authenticated,
            role=role,
        )

        return SimpleNamespace(user=user)

    def test_chef_can_access_chef_endpoint(self):
        request = self.make_request("CHEF")

        self.assertTrue(
            IsChef().has_permission(request, None)
        )

    def test_waiter_cannot_access_chef_endpoint(self):
        request = self.make_request("WAITER")

        self.assertFalse(
            IsChef().has_permission(request, None)
        )

    def test_customer_cannot_access_admin_endpoint(self):
        request = self.make_request("CUSTOMER")

        self.assertFalse(
            IsAdmin().has_permission(request, None)
        )

    def test_admin_can_access_admin_endpoint(self):
        request = self.make_request("ADMIN")

        self.assertTrue(
            IsAdmin().has_permission(request, None)
        )

    def test_unauthenticated_user_is_denied(self):
        request = self.make_request(
            "CHEF",
            authenticated=False,
        )

        self.assertFalse(
            IsChef().has_permission(request, None)
        )

    def test_staff_member_includes_waiter_and_chef(self):
        waiter_request = self.make_request("WAITER")
        chef_request = self.make_request("CHEF")

        self.assertTrue(
            IsStaffMember().has_permission(waiter_request, None)
        )

        self.assertTrue(
            IsStaffMember().has_permission(chef_request, None)
        )
