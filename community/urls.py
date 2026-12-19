from django.urls import path

from community.views import developer_detail, developer_list, profile_edit, project_detail


urlpatterns = [
    path("developers/", developer_list, name="developers"),
    path("developers/<slug:handle>/", developer_detail, name="developer_detail"),
    path("profile/edit/", profile_edit, name="profile_edit"),
    path("projects/<slug:slug>/", project_detail, name="project_detail"),
]
