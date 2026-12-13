
from django.conf import settings
from django.db import models
from django.db.models import Q


class WaiterShift(models.Model):

    waiter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="waiter_shifts",
    )

    started_at = models.DateTimeField(
        auto_now_add=True,
    )

    ended_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_assigned_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["waiter"],
                condition=Q(ended_at__isnull=True),
                name="unique_active_shift_per_waiter",
            )
        ]

        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.waiter.username} - {self.started_at}"
