from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from django.shortcuts import render

from projects.models import Project
from widgets.models import WidgetConfig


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
    return render(request, "studio/foundation.html", {})


@login_required
def studio_project(request, project_id):
    project = get_object_or_404(Project, pk=project_id, owner=request.user)
    return render(request, "studio/project_foundation.html", {"project": project})


@login_required
def studio_widget(request, widget_id):
    widget = get_object_or_404(
        WidgetConfig,
        pk=widget_id,
        project__owner=request.user,
    )
    return render(request, "studio/widget_foundation.html", {"widget": widget})
