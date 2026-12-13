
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


class TableSession(models.Model):

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        CLOSED = "CLOSED", "Closed"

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
