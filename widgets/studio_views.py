from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.utils.dateparse import parse_date
from django.utils import timezone
from datetime import timedelta

from projects.models import Project
from widgets.forms import WidgetCreateForm, WidgetEditForm
from widgets.models import WidgetConfig, WidgetEvent


def _owned_widget(request, widget_id):
    return get_object_or_404(
        WidgetConfig.objects.select_related("project"),
        pk=widget_id,
        project__owner=request.user,
    )


def _embed_snippets(request, widget):
    script_url = request.build_absolute_uri(static("widgets/widget.js"))
    public_id = str(widget.public_id)
    inline = (
        f'<div data-glint-widget="{public_id}"></div>\n'
        f'<script src="{script_url}" defer></script>'
    )
    floating = (
        f'<script src="{script_url}"\n'
        f'  data-glint-id="{public_id}"\n'
        '  data-glint-position="floating"\n'
        "  defer></script>"
    )
    return {"inline": inline, "floating": floating}


def _analytics_context(request, project_id=None, widget_id=None):
    widgets = WidgetConfig.objects.filter(project__owner=request.user)
    events = WidgetEvent.objects.filter(widget__project__owner=request.user)
    selected_project = None
    selected_widget = None

    if project_id:
        selected_project = get_object_or_404(
            Project,
            pk=project_id,
            owner=request.user,
        )
        widgets = widgets.filter(project=selected_project)
        events = events.filter(widget__project=selected_project)
    if widget_id:
        selected_widget = get_object_or_404(
            WidgetConfig,
            pk=widget_id,
            project__owner=request.user,
        )
        widgets = widgets.filter(pk=selected_widget.pk)
        events = events.filter(widget=selected_widget)

    from_date = parse_date(request.GET.get("from", "") or "")
    to_date = parse_date(request.GET.get("to", "") or "")
    range_name = request.GET.get("range", "")
    if range_name in {"7", "30", "90"} and not request.GET.get("from") and not request.GET.get("to"):
        to_date = timezone.localdate()
        from_date = to_date - timedelta(days=int(range_name) - 1)
        range_name = range_name
    elif from_date or to_date:
        range_name = "custom"
    else:
        range_name = "30"
        to_date = timezone.localdate()
        from_date = to_date - timedelta(days=29)
    if (
        (request.GET.get("from") and not from_date)
        or (request.GET.get("to") and not to_date)
    ):
        messages.error(request, "Use YYYY-MM-DD for analytics date filters.")
        from_date = to_date = None
    if from_date:
        events = events.filter(created_at__date__gte=from_date)
    if to_date:
        events = events.filter(created_at__date__lte=to_date)

    impression_count = events.filter(
        event_type=WidgetEvent.EventType.IMPRESSION
    ).count()
    click_count = events.filter(
        event_type=WidgetEvent.EventType.CLICK
    ).count()
    click_through_rate = (
        round((click_count / impression_count) * 100, 1)
        if impression_count
        else 0
    )
    impression_filter = Q(
        events__event_type=WidgetEvent.EventType.IMPRESSION
    )
    click_filter = Q(events__event_type=WidgetEvent.EventType.CLICK)
    if from_date:
        impression_filter &= Q(events__created_at__date__gte=from_date)
        click_filter &= Q(events__created_at__date__gte=from_date)
    if to_date:
        impression_filter &= Q(events__created_at__date__lte=to_date)
        click_filter &= Q(events__created_at__date__lte=to_date)

    widget_summaries = widgets.annotate(
        impressions=Count(
            "events",
            filter=impression_filter,
        ),
        clicks=Count(
            "events",
            filter=click_filter,
        ),
    ).order_by("-updated_at")
    project_summaries = (
        Project.objects.filter(owner=request.user)
        .annotate(
            impressions=Count(
                "widgets__events",
                filter=Q(
                    widgets__events__event_type=WidgetEvent.EventType.IMPRESSION,
                    **({"widgets__events__created_at__date__gte": from_date} if from_date else {}),
                )
                & (Q(widgets__events__created_at__date__lte=to_date) if to_date else Q()),
            ),
            clicks=Count(
                "widgets__events",
                filter=Q(
                    widgets__events__event_type=WidgetEvent.EventType.CLICK,
                    **({"widgets__events__created_at__date__gte": from_date} if from_date else {}),
                )
                & (Q(widgets__events__created_at__date__lte=to_date) if to_date else Q()),
            ),
        )
        .order_by("-impressions", "-clicks", "-updated_at")
    )
    if project_id:
        project_summaries = project_summaries.filter(pk=project_id)
    if widget_id:
        project_summaries = project_summaries.filter(widgets__pk=widget_id).distinct()

    daily_events = (
        events.annotate(day=TruncDate("created_at"))
        .values("day", "event_type")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    daily_totals = {}
    if from_date:
        day = from_date
        while day <= (to_date or timezone.localdate()):
            daily_totals[day.isoformat()] = {"impressions": 0, "clicks": 0}
            day += timedelta(days=1)
    for row in daily_events:
        day = str(row["day"])
        if day not in daily_totals:
            daily_totals[day] = {"impressions": 0, "clicks": 0}
        key = "impressions" if row["event_type"] == WidgetEvent.EventType.IMPRESSION else "clicks"
        daily_totals[day][key] = row["count"]
    traffic_chart = [
        {"date": day, "impressions": values["impressions"], "clicks": values["clicks"]}
        for day, values in sorted(daily_totals.items())
    ]
    recent_events = (
        events.select_related("widget", "widget__project")
        .order_by("-created_at")[:20]
    )
    return {
        "selected_project": selected_project,
        "selected_widget": selected_widget,
        "from_date": request.GET.get("from", ""),
        "to_date": request.GET.get("to", ""),
        "range_name": range_name,
        "impression_count": impression_count,
        "click_count": click_count,
        "click_through_rate": click_through_rate,
        "widget_summaries": widget_summaries,
        "project_summaries": project_summaries,
        "traffic_chart": traffic_chart,
        "recent_events": recent_events,
    }


def _preview_document(request, widget):
    script_url = request.build_absolute_uri(static("widgets/widget.js"))
    public_id = str(widget.public_id)
    if widget.position == WidgetConfig.Position.FLOATING:
        content = (
            f'<script src="{script_url}" data-glint-id="{public_id}" '
            'data-glint-position="floating" data-glint-preview="1" defer></script>'
        )
    else:
        content = (
            f'<div data-glint-widget="{public_id}"></div>'
            f'<script src="{script_url}" data-glint-preview="1" defer></script>'
        )
    return (
        '<!doctype html><html><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<style>html,body{margin:0;min-height:100%;background:#f4f4f2;}'
        'body{padding:24px;font-family:system-ui,sans-serif;}'
        '</style></head><body>'
        f"{content}</body></html>"
    )


@login_required
def widget_list(request):
    widgets = (
        WidgetConfig.objects.filter(project__owner=request.user)
        .select_related("project")
        .order_by("-updated_at")
    )
    return render(
        request,
        "studio/widgets/list.html",
        {"widgets": widgets},
    )


@login_required
def widget_create(request):
    project_id = request.GET.get("project")
    initial = {}
    if project_id:
        project = get_object_or_404(
            Project,
            pk=project_id,
            owner=request.user,
        )
        initial["project"] = project

    form = WidgetCreateForm(
        request.POST or None,
        owner=request.user,
        initial=initial,
    )
    if request.method == "POST" and form.is_valid():
        widget = form.save()
        messages.success(request, "Widget created.")
        return redirect("widgets:studio_widget", widget_id=widget.pk)
    return render(
        request,
        "studio/widgets/add.html",
        {"form": form},
    )


@login_required
def widget_edit(request, widget_id):
    widget = _owned_widget(request, widget_id)
    form = WidgetEditForm(request.POST or None, instance=widget)
    if request.method == "POST" and form.is_valid():
        widget = form.save()
        messages.success(request, "Widget configuration saved.")
        return redirect("widgets:studio_widget", widget_id=widget.pk)
    return render(
        request,
        "studio/widgets/edit.html",
        {
            "widget": widget,
            "form": form,
            "preview_document": _preview_document(request, widget),
            "embed_snippets": _embed_snippets(request, widget),
        },
    )


@login_required
def widget_preview(request, widget_id):
    widget = _owned_widget(request, widget_id)
    return render(
        request,
        "studio/widgets/preview.html",
        {
            "widget": widget,
            "preview_document": _preview_document(request, widget),
        },
    )


@login_required
def widget_embed(request, widget_id):
    widget = _owned_widget(request, widget_id)
    return render(
        request,
        "studio/widgets/embed.html",
        {
            "widget": widget,
            "embed_snippets": _embed_snippets(request, widget),
        },
    )


@login_required
def widget_delete(request, widget_id):
    widget = _owned_widget(request, widget_id)
    if request.method == "POST":
        widget.delete()
        messages.success(request, "Widget deleted.")
        return redirect("widgets:studio_widgets")
    return render(
        request,
        "studio/widgets/delete.html",
        {"widget": widget},
    )


@login_required
def analytics(request):
    return render(
        request,
        "studio/analytics.html",
        _analytics_context(request),
    )


@login_required
def widget_analytics(request, widget_id):
    return render(
        request,
        "studio/analytics.html",
        _analytics_context(request, widget_id=widget_id),
    )


@login_required
def project_analytics(request, project_id):
    return render(
        request,
        "studio/analytics.html",
        _analytics_context(request, project_id=project_id),
    )
