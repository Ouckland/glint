from django import forms

from projects.github import (
    normalize_github_repository_url,
    parse_github_repository_url,
)
from projects.models import Project


class ProjectCreateForm(forms.Form):
    name = forms.CharField(
        label="Project name",
        max_length=255,
        required=False,
        help_text="Required when you are not connecting a GitHub repository.",
    )
    repository_url = forms.URLField(
        label="GitHub repository URL (optional)",
        required=False,
        help_text="Connect a public GitHub repository to enable Glint Widget.",
    )

    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner

    def clean_repository_url(self):
        repository_url = self.cleaned_data["repository_url"]
        if not repository_url:
            return ""
        try:
            owner, repository = parse_github_repository_url(repository_url)
        except ValueError as exc:
            raise forms.ValidationError(str(exc)) from exc

        normalized_url = normalize_github_repository_url(repository_url)
        if self.owner and Project.objects.filter(
            owner=self.owner,
            github_owner=owner.lower(),
            github_repo=repository.lower(),
        ).exists():
            raise forms.ValidationError(
                "You already added this repository."
            )
        return normalized_url

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get("repository_url") and not cleaned_data.get("name"):
            self.add_error("name", "Enter a project name when no repository is linked.")
        return cleaned_data


class ProjectEditForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["name", "slug"]
        widgets = {
            "name": forms.TextInput(),
            "slug": forms.TextInput(),
        }

    def clean_slug(self):
        slug = self.cleaned_data["slug"]
        if (
            Project.objects.filter(slug=slug)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError("This project slug is already in use.")
        return slug
