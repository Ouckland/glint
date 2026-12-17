from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from widgets.models import WidgetConfig
from widgets.serializers import PublicWidgetSerializer


class PublicWidgetConfigurationView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request, public_id):
        widget = get_object_or_404(
            WidgetConfig.objects.select_related("project"),
            public_id=public_id,
            is_active=True,
            project__isnull=False,
        )
        return Response(PublicWidgetSerializer(widget).data)
