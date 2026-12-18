from django.urls import path

from projects.views import (
    project_add,
    project_delete,
    project_detail,
    project_edit,
    project_list,
    project_refresh,
)
from widgets.studio_views import project_analytics


app_name = "projects"

urlpatterns = [
    path("", project_list, name="studio_projects"),
    path("add/", project_add, name="studio_project_add"),
    path("<uuid:project_id>/", project_detail, name="studio_project"),
    path("<uuid:project_id>/edit/", project_edit, name="studio_project_edit"),
    path(
        "<uuid:project_id>/refresh/",
        project_refresh,
        name="studio_project_refresh",
    ),
    path(
        "<uuid:project_id>/delete/",
        project_delete,
        name="studio_project_delete",
    ),
    path(
        "<uuid:project_id>/analytics/",
        project_analytics,
        name="studio_project_analytics",
    ),
]
