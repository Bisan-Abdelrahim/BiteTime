
from rest_framework.permissions import BasePermission


class HasRole(BasePermission):
    """
    Base permission for checking user roles.
    """

    allowed_roles = ()

    def has_permission(self, request, view):
        user = request.user

        return (
            user
            and user.is_authenticated
            and user.role in self.allowed_roles
        )


class IsAdmin(HasRole):
    allowed_roles = ("ADMIN",)


class IsCustomer(HasRole):
    allowed_roles = ("CUSTOMER",)


class IsWaiter(HasRole):
    allowed_roles = ("WAITER",)


class IsChef(HasRole):
    allowed_roles = ("CHEF",)


class IsStaffMember(HasRole):
    allowed_roles = ("WAITER", "CHEF", "ADMIN")


class IsWaiterOrAdmin(HasRole):
    allowed_roles = ("WAITER", "ADMIN")


class IsChefOrAdmin(HasRole):
    allowed_roles = ("CHEF", "ADMIN")
