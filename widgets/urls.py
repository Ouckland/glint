from django.urls import path

from widgets.views import (
    PublicWidgetConfigurationView,
    WidgetEventView,
)


urlpatterns = [
    path(
        "<uuid:public_id>/events/",
        WidgetEventView.as_view(),
        name="widget-events",
    ),
    path(
        "<uuid:public_id>/",
        PublicWidgetConfigurationView.as_view(),
        name="public-widget-configuration",
    ),
]
