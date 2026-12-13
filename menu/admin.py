
from django.contrib import admin

from .models import Category, Allergen, MenuItem


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "is_active",
        "created_at",
    )

    list_filter = ("is_active",)

    search_fields = ("name",)


@admin.register(Allergen)
class AllergenAdmin(admin.ModelAdmin):

    list_display = ("name",)

    search_fields = ("name",)


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "category",
        "price",
        "estimated_prep_minutes",
        "is_available",
    )

    list_filter = (
        "category",
        "is_available",
        "allergens",
    )

    search_fields = (
        "name",
        "description",
    )

    filter_horizontal = ("allergens",)
