from django.contrib import admin, messages

from projects.models import Project
from projects.services.github import synchronize_project


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "owner",
        "github_owner",
        "github_repo",
        "star_count",
        "last_synced_at",
        "updated_at",
    )
    search_fields = ("name", "github_owner", "github_repo", "repository_url")
    readonly_fields = (
        "github_owner",
        "github_repo",
        "star_count",
        "last_synced_at",
        "created_at",
        "updated_at",
    )
    autocomplete_fields = ("owner",)
    actions = ["sync_github_metadata"]

    @admin.action(description="Synchronize GitHub metadata")
    def sync_github_metadata(self, request, queryset):
        synchronized = 0
        for project in queryset:
            try:
                synchronized += int(synchronize_project(project, force=True))
            except Exception as exc:
                self.message_user(
                    request,
                    f"{project}: {exc}",
                    level=messages.ERROR,
                )
        if synchronized:
            self.message_user(
                request,
                f"Synchronized {synchronized} project(s).",
                level=messages.SUCCESS,
            )
