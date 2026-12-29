
from django.core.validators import MinValueValidator
from django.db import models


class Category(models.Model):

    name = models.CharField(
        max_length=100,
        unique=True,
    )

    description = models.TextField(blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name


class Allergen(models.Model):

    name = models.CharField(
        max_length=100,
        unique=True,
    )

    def __str__(self):
        return self.name


class MenuItem(models.Model):

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="menu_items",
    )

    name = models.CharField(max_length=150)

    description = models.TextField(blank=True)

    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )

    estimated_prep_minutes = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)],
    )

    is_available = models.BooleanField(default=True)

    allergens = models.ManyToManyField(
        Allergen,
        blank=True,
        related_name="menu_items",
    )

    thumbnail = models.ImageField(
        upload_to="menu/thumbnails/",
        null=True,
        blank=True,
    )
    station = models.ForeignKey(
    "kitchen.KitchenStation",
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="menu_items",
)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name
