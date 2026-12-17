from django.urls import path

from widgets.views import PublicWidgetConfigurationView


urlpatterns = [
    path(
        "<uuid:public_id>/",
        PublicWidgetConfigurationView.as_view(),
        name="public-widget-configuration",
    ),
]
