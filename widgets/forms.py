from django import forms

from projects.models import Project
from widgets.models import WidgetConfig


class WidgetCreateForm(forms.ModelForm):
    project = forms.ModelChoiceField(queryset=Project.objects.none())

    class Meta:
        model = WidgetConfig
        fields = [
            "project",
            "position",
            "theme",
            "message",
            "button_label",
            "show_star_count",
            "is_active",
        ]

    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].queryset = Project.objects.filter(
            owner=owner,
            repository_url__gt="",
        )


class WidgetEditForm(forms.ModelForm):
    class Meta:
        model = WidgetConfig
        fields = [
            "position",
            "theme",
            "message",
            "button_label",
            "show_star_count",
            "is_active",
        ]
