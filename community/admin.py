from django.contrib import admin

from django.contrib import messages
from django.utils import timezone

from community.models import (
    Category,
    CommunityNotification,
    DeveloperProfile,
    ProjectPublication,
    ProjectReport,
    Technology,
)


@admin.register(DeveloperProfile)
class DeveloperProfileAdmin(admin.ModelAdmin):
    list_display = ("handle", "display_name", "user", "is_public", "updated_at")
    list_filter = ("is_public",)
    search_fields = ("handle", "display_name", "user__email", "user__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(ProjectPublication)
class ProjectPublicationAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "project",
        "publication_status",
        "project_status",
        "published_at",
    )
    list_filter = ("publication_status", "project_status", "category")
    search_fields = ("title", "slug", "project__name", "project__github_repo")
    readonly_fields = ("published_at", "created_at", "updated_at")
    autocomplete_fields = ("project", "category", "technologies")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Technology)
class TechnologyAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(ProjectReport)
class ProjectReportAdmin(admin.ModelAdmin):
    list_display = (
        "publication",
        "reason",
        "reporter",
        "status",
        "created_at",
    )
    list_filter = ("status", "reason", "created_at")
    search_fields = (
        "publication__title",
        "publication__slug",
        "reporter__username",
        "details",
    )
    readonly_fields = ("reporter", "publication", "created_at", "updated_at")
    actions = ("dismiss_reports", "mark_reports_reviewed", "unpublish_reported_projects")

    @admin.action(description="Dismiss selected reports")
    def dismiss_reports(self, request, queryset):
        queryset.update(
            status=ProjectReport.Status.DISMISSED,
            moderator=request.user,
            resolved_at=timezone.now(),
        )

    @admin.action(description="Mark selected reports reviewed")
    def mark_reports_reviewed(self, request, queryset):
        queryset.update(
            status=ProjectReport.Status.REVIEWED,
            moderator=request.user,
            resolved_at=timezone.now(),
        )

    @admin.action(description="Unpublish projects for selected reports")
    def unpublish_reported_projects(self, request, queryset):
        publication_ids = list(queryset.values_list("publication_id", flat=True).distinct())
        unpublished = ProjectPublication.objects.filter(
            pk__in=publication_ids,
            publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
        ).update(publication_status=ProjectPublication.PublicationStatus.UNPUBLISHED)
        queryset.update(
            status=ProjectReport.Status.ACTIONED,
            moderator=request.user,
            resolved_at=timezone.now(),
        )
        self.message_user(
            request,
            f"{unpublished} project(s) unpublished.",
            messages.SUCCESS,
        )


@admin.register(CommunityNotification)
class CommunityNotificationAdmin(admin.ModelAdmin):
    list_display = (
        "recipient",
        "actor",
        "publication",
        "notification_type",
        "read_at",
        "created_at",
    )
    list_filter = ("notification_type", "read_at", "created_at")
    search_fields = (
        "recipient__username",
        "actor__username",
        "publication__title",
    )
