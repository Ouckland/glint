from django.contrib import admin

from django.db.models import Count, Q

from widgets.models import WidgetConfig, WidgetEvent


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

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            impression_count=Count(
                "events",
                filter=Q(events__event_type=WidgetEvent.EventType.IMPRESSION),
            ),
            click_count=Count(
                "events",
                filter=Q(events__event_type=WidgetEvent.EventType.CLICK),
            ),
        )


@admin.register(WidgetEvent)
class WidgetEventAdmin(admin.ModelAdmin):
    list_display = ("widget", "event_type", "origin_domain", "created_at")
    list_filter = ("event_type", "created_at")
    search_fields = ("widget__public_id", "origin_domain")
    readonly_fields = ("widget", "event_type", "origin_domain", "created_at")
