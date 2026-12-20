
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Order(models.Model):

    class Status(models.TextChoices):
        PLACED = "PLACED", "Placed"
        QUEUED = "QUEUED", "Queued"
        IN_PREP = "IN_PREP", "In Preparation"
        READY = "READY", "Ready"
        SERVED = "SERVED", "Served"
        CANCELLED = "CANCELLED", "Cancelled"

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
    )

    table_session = models.ForeignKey(
        "restaurant.TableSession",
        on_delete=models.PROTECT,
        related_name="orders",
    )

    table_number = models.PositiveSmallIntegerField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLACED,
    )

    menu_items = models.ManyToManyField(
        "menu.MenuItem",
        through="OrderItem",
        related_name="orders",
    )

    placed_at = models.DateTimeField(auto_now_add=True)

    prep_started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    estimated_ready_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-placed_at"]

    def __str__(self):
        return f"Order {self.pk} - Table {self.table_number}"


class OrderItem(models.Model):

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
    )

    menu_item = models.ForeignKey(
        "menu.MenuItem",
        on_delete=models.PROTECT,
        related_name="order_items",
    )

    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )

    unit_price_at_time = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )

    special_instructions = models.TextField(
        blank=True,
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="order_item_positive_quantity",
            ),
            models.CheckConstraint(
                condition=Q(unit_price_at_time__gte=0),
                name="order_item_non_negative_price",
            ),
        ]

    @property
    def subtotal(self):
        return self.quantity * self.unit_price_at_time

    def __str__(self):
        return f"{self.quantity} x {self.menu_item.name}"
