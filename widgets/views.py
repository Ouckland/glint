from urllib.parse import urlparse

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ParseError
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from projects.services.github import (
    GitHubRepositoryError,
    synchronize_project,
)
from widgets.models import WidgetConfig, WidgetEvent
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
        try:
            force_refresh = request.query_params.get("refresh") in {"1", "true"}
            if force_refresh:
                synchronize_project(widget.project, force=True)
            else:
                synchronize_project(widget.project)
        except GitHubRepositoryError:
            # Public widget reads must remain available; synchronize_project
            # does not modify project metadata until GitHub succeeds.
            pass
        return Response(PublicWidgetSerializer(widget).data)


class WidgetEventRateThrottle(AnonRateThrottle):
    scope = "widget_events"


def normalize_origin(value):
    if not isinstance(value, str) or len(value) > 2048:
        raise ValidationError("Invalid origin.")
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValidationError("Invalid origin.")
    if parsed.username or parsed.password:
        raise ValidationError("Invalid origin.")
    try:
        domain = parsed.hostname.rstrip(".").lower()
    except (AttributeError, UnicodeError) as exc:
        raise ValidationError("Invalid origin.") from exc
    if not domain or len(domain) > 255:
        raise ValidationError("Invalid origin.")
    return domain


class WidgetEventView(APIView):
    authentication_classes = []
    permission_classes = []
    throttle_classes = [WidgetEventRateThrottle]

    def post(self, request, public_id):
        content_length = request.META.get("CONTENT_LENGTH")
        if content_length:
            try:
                if int(content_length) > 2048:
                    raise ParseError("Request body is too large.")
            except (TypeError, ValueError) as exc:
                raise ParseError("Malformed request.") from exc

        try:
            if len(request.body) > 2048:
                raise ParseError("Request body is too large.")
            payload = request.data
        except ParseError:
            raise
        except Exception as exc:
            raise ParseError("Malformed request.") from exc
        if not isinstance(payload, dict) or set(payload) - {"event_type", "origin"}:
            raise ParseError("Malformed request.")

        event_type = payload.get("event_type")
        if event_type not in {
            WidgetEvent.EventType.IMPRESSION,
            WidgetEvent.EventType.CLICK,
        }:
            raise ParseError("Invalid event type.")

        try:
            origin_domain = normalize_origin(payload.get("origin"))
        except ValidationError as exc:
            raise ParseError(str(exc)) from exc

        widget = get_object_or_404(
            WidgetConfig,
            public_id=public_id,
            is_active=True,
        )
        WidgetEvent.objects.create(
            widget=widget,
            event_type=event_type,
            origin_domain=origin_domain,
        )
        return Response({"accepted": True})
