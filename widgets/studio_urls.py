from django.urls import path

from widgets.studio_views import (
    analytics,
    widget_create,
    widget_delete,
    widget_edit,
    widget_embed,
    widget_list,
    widget_preview,
    widget_analytics,
)


app_name = "widgets"

urlpatterns = [
    path("", widget_list, name="studio_widgets"),
    path("analytics/", analytics, name="studio_analytics"),
    path("add/", widget_create, name="studio_widget_add"),
    path("<uuid:widget_id>/", widget_edit, name="studio_widget"),
    path("<uuid:widget_id>/preview/", widget_preview, name="studio_widget_preview"),
    path("<uuid:widget_id>/embed/", widget_embed, name="studio_widget_embed"),
    path(
        "<uuid:widget_id>/analytics/",
        widget_analytics,
        name="studio_widget_analytics",
    ),
    path("<uuid:widget_id>/delete/", widget_delete, name="studio_widget_delete"),
]
