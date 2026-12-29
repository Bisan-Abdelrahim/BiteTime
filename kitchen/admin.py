from django.contrib import admin

from .models import KitchenStation


@admin.register(KitchenStation)
class KitchenStationAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "backlog_limit_minutes",
    )

    search_fields = ("name",)