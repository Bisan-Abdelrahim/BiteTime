
import secrets
import string

from django.conf import settings
from django.db import models
from django.db.models import Q


class Table(models.Model):
    number = models.PositiveSmallIntegerField(unique=True)

    capacity = models.PositiveSmallIntegerField(default=4)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Table {self.number}"


def generate_join_code():
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(10))


class TableSession(models.Model):

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        CLOSED = "CLOSED", "Closed"

    join_code = models.CharField(
        max_length=10, unique=True, default=generate_join_code, editable=False
    )

    table = models.ForeignKey(
        Table,
        on_delete=models.PROTECT,
        related_name="sessions",
    )

    customers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="table_sessions",
        blank=True,
    )

    assigned_waiter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_table_sessions",
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    started_at = models.DateTimeField(auto_now_add=True)

    closed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="closed_table_sessions",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["table"],
                condition=Q(status="ACTIVE"),
                name="unique_active_session_per_table",
            )
        ]

    def __str__(self):
        return f"Session {self.id} - Table {self.table.number}"

class WaiterCall(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        RESOLVED = "RESOLVED", "Resolved"

    table_session = models.ForeignKey(
        TableSession,
        on_delete=models.PROTECT,
        related_name="waiter_calls",
    )

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="waiter_calls",
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    resolved_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["table_session"],
                condition=Q(status="PENDING"),
                name="unique_pending_waiter_call",
            )
        ]
