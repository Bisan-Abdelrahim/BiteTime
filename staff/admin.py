
from django.contrib import admin

from .models import WaiterShift


@admin.register(WaiterShift)
class WaiterShiftAdmin(admin.ModelAdmin):

    list_display = (
        "waiter",
        "started_at",
        "ended_at",
        "last_assigned_at",
    )

    list_filter = ("started_at", "ended_at")

    search_fields = ("waiter__username",)

    readonly_fields = (
        "started_at",
        "ended_at",
        "last_assigned_at",
    )
