"""
URL configuration for Glint Widget.
"""

from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from config.views import (
    marketing_page,
    studio_app,
    studio_project,
    studio_widget,
)


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("", lambda request: marketing_page(request, "home"), name="home"),
    path("widget/", lambda request: marketing_page(request, "widget"), name="widget"),
    path("studio/", lambda request: marketing_page(request, "studio"), name="studio"),
    path(
        "community/",
        lambda request: marketing_page(request, "community"),
        name="community",
    ),
    path("accounts/", include("accounts.urls")),
    path("studio/app/", studio_app, name="studio_app"),
    path(
        "studio/app/projects/<uuid:project_id>/",
        studio_project,
        name="studio_project",
    ),
    path(
        "studio/app/widgets/<uuid:widget_id>/",
        studio_widget,
        name="studio_widget",
    ),
    path("admin/", admin.site.urls),
    path("api/v1/health/", health),
    path("api/v1/widgets/", include("widgets.urls")),
]
