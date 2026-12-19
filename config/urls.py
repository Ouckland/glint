"""
URL configuration for Glint Widget.
"""

from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse
from django.urls import include, path

from config.views import (
    marketing_page,
    studio_app,
)


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("", lambda request: marketing_page(request, "home"), name="home"),
    path("widget/", lambda request: marketing_page(request, "widget"), name="widget"),
    path("studio/", lambda request: marketing_page(request, "studio"), name="studio"),
    path(
        "community/",
        include(("community.urls", "community"), namespace="community"),
    ),
    path(
        "community/",
        lambda request: marketing_page(request, "community"),
        name="community",
    ),
    path(
        "studio/app/projects/<uuid:project_id>/community/",
        include(
            ("community.studio_urls", "community_studio"),
            namespace="community_studio",
        ),
    ),
    path("accounts/", include("accounts.urls")),
    path("studio/app/", studio_app, name="studio_app"),
    path("studio/app/projects/", include("projects.urls")),
    path("studio/app/widgets/", include("widgets.studio_urls")),
    path("admin/", admin.site.urls),
    path("api/v1/health/", health),
    path("api/v1/widgets/", include("widgets.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
