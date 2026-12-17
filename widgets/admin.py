from django.contrib import admin

from widgets.models import WidgetConfig


@admin.register(WidgetConfig)
class WidgetConfigAdmin(admin.ModelAdmin):
    list_display = (
        "project",
        "public_id",
        "position",
        "theme",
        "is_active",
        "updated_at",
    )
    list_filter = ("position", "theme", "is_active")
    search_fields = ("project__name", "project__github_owner", "project__github_repo")
    readonly_fields = ("public_id", "created_at", "updated_at")
