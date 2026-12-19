from django.urls import path

from community.views import (
    bookmarked_projects,
    developer_detail,
    developer_list,
    discovery_home,
    mark_notifications_read,
    notifications,
    profile_edit,
    project_directory,
    project_detail,
    report_project,
    toggle_project_bookmark,
    toggle_project_like,
)


urlpatterns = [
    path("", discovery_home, name="home"),
    path("projects/", project_directory, name="projects"),
    path("bookmarks/", bookmarked_projects, name="bookmarks"),
    path("notifications/", notifications, name="notifications"),
    path(
        "notifications/read/",
        mark_notifications_read,
        name="notifications_mark_read",
    ),
    path("developers/", developer_list, name="developers"),
    path("developers/<slug:handle>/", developer_detail, name="developer_detail"),
    path("profile/edit/", profile_edit, name="profile_edit"),
    path("projects/<slug:slug>/like/", toggle_project_like, name="project_like"),
    path(
        "projects/<slug:slug>/bookmark/",
        toggle_project_bookmark,
        name="project_bookmark",
    ),
    path("projects/<slug:slug>/report/", report_project, name="project_report"),
    path("projects/<slug:slug>/", project_detail, name="project_detail"),
]
