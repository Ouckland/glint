from django.contrib import admin

from community.models import Category, DeveloperProfile, ProjectPublication, Technology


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
