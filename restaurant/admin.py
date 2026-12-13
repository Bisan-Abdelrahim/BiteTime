
from django.contrib import admin

from .models import Table, TableSession


@admin.register(Table)
class TableAdmin(admin.ModelAdmin):

    list_display = (
        "number",
        "capacity",
        "is_active",
        "created_at",
    )

    list_filter = ("is_active",)

    search_fields = ("number",)

    readonly_fields = (
        "created_at",
        "updated_at",
    )


@admin.register(TableSession)
class TableSessionAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "table",
        "assigned_waiter",
        "status",
        "started_at",
        "closed_at",
    )

    list_filter = ("status",)

    readonly_fields = (
        "started_at",
        "closed_at",
    )
