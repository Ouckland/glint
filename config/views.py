from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from django.shortcuts import render

from projects.models import Project
from widgets.models import WidgetConfig, WidgetEvent


def marketing_page(request, page):
    active = {
        "home": "home",
        "widget": "widget",
        "studio": "studio",
        "community": "community",
    }.get(page)
    return render(
        request,
        f"marketing/{page}.html",
        {
            "active_nav": active,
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


@login_required
def studio_widget(request, widget_id):
    widget = get_object_or_404(
        WidgetConfig,
        pk=widget_id,
        project__owner=request.user,
    )
    return render(request, "studio/widget_foundation.html", {"widget": widget})
