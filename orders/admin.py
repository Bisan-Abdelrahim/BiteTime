
from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):

    model = OrderItem
    extra = 0

    readonly_fields = (
        "menu_item",
        "quantity",
        "unit_price_at_time",
        "special_instructions",
    )

    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "customer",
        "table_number",
        "status",
        "placed_at",
    )

    list_filter = (
    "status",
    "table_number",
    ("archived_at", admin.EmptyFieldListFilter),
    )

    search_fields = ("customer__username",)

    readonly_fields = (
        "customer",
        "table_session",
        "table_number",
        "status",
        "placed_at",
        "prep_started_at",
        "estimated_ready_at",
        "completed_at",
    )

    inlines = [OrderItemInline]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
