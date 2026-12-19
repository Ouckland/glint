from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from django.urls import reverse

from projects.models import Project
from widgets.models import WidgetConfig, WidgetEvent


MARKETING_PAGE_METADATA = {
    "home": {
        "title": "Glint — Give your work its moment",
        "description": (
            "Glint helps developers make useful projects easier to see, "
            "support and understand."
        ),
    },
    "widget": {
        "title": "Glint Widget — Project support for any website",
        "description": (
            "A lightweight, framework-independent widget for bringing "
            "repository support into the page visitors already use."
        ),
    },
    "studio": {
        "title": "Glint Studio — Project and widget workspace",
        "description": (
            "A private workspace for managing projects, widgets and "
            "engagement analytics."
        ),
    },
    "community": {
        "title": "Glint Community — Discover and support developer projects",
        "description": (
            "Discover projects shared by developers, explore by category or "
            "technology, and save work you want to revisit."
        ),
    },
}


def marketing_page(request, page):
    active = {
        "home": "home",
        "widget": "widget",
        "studio": "studio",
        "community": "community",
    }.get(page)
    site_url = settings.SITE_URL.rstrip("/") or request.build_absolute_uri(
        "/"
    ).rstrip("/")
    page_metadata = {
        **MARKETING_PAGE_METADATA[page],
        "canonical_url": f"{site_url}{reverse(page)}",
    }
    return render(
        request,
        f"marketing/{page}.html",
        {
            "active_nav": active,
            "page_metadata": page_metadata,
            "site_url": site_url,
        },
    )


@login_required
def studio_app(request):
    projects = Project.objects.filter(owner=request.user)
    widgets = WidgetConfig.objects.filter(project__owner=request.user)
    events = WidgetEvent.objects.filter(widget__project__owner=request.user)
    recent_projects = projects.order_by("-updated_at")[:5]
    recent_events = (
        events.select_related("widget", "widget__project")
        .order_by("-created_at")[:8]
    )
    return render(
        request,
        "studio/overview.html",
        {
            "project_count": projects.count(),
            "widget_count": widgets.count(),
            "impression_count": events.filter(
                event_type=WidgetEvent.EventType.IMPRESSION
            ).count(),
            "click_count": events.filter(
                event_type=WidgetEvent.EventType.CLICK
            ).count(),
            "recent_projects": recent_projects,
            "recent_events": recent_events,
        },
    )
