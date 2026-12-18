from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static

from projects.models import Project
from widgets.forms import WidgetCreateForm, WidgetEditForm
from widgets.models import WidgetConfig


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
