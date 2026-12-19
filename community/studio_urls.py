from django.urls import path

from community.views import manage_project, project_preview, unpublish_project


app_name = "community_studio"

urlpatterns = [
    path("", manage_project, name="manage_project"),
    path("preview/", project_preview, name="project_preview"),
    path("unpublish/", unpublish_project, name="unpublish_project"),
]
