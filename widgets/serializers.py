from rest_framework import serializers

from widgets.models import WidgetConfig


class PublicWidgetSerializer(serializers.Serializer):
    project = serializers.SerializerMethodField()
    widget = serializers.SerializerMethodField()

    def get_project(self, obj):
        return {
            "name": obj.project.name,
            "repository_url": obj.project.repository_url,
            "star_count": obj.project.star_count,
        }

    def get_widget(self, obj):
        return {
            "position": obj.position,
            "theme": obj.theme,
            "message": obj.message,
            "button_label": obj.button_label,
            "show_star_count": obj.show_star_count,
        }

    class Meta:
        model = WidgetConfig
