from urllib.parse import urlsplit

from django import forms
from django.core.exceptions import ValidationError

from community.models import (
    Category,
    DeveloperProfile,
    ProjectPublication,
    ProjectReport,
    Technology,
)
from community.services import get_or_create_technologies, parse_technology_names


def _validate_public_url(value, allowed_hosts=None):
    if not value:
        return value
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise ValidationError("Enter a valid HTTP or HTTPS URL.")
    if allowed_hosts and parsed.hostname.casefold() not in allowed_hosts:
        raise ValidationError("Use a URL hosted on github.com.")
    return value


class DeveloperProfileForm(forms.ModelForm):
    technology_names = forms.CharField(
        required=False,
        label="Skills and technologies",
        help_text="Separate up to 10 technologies with commas.",
    )

    class Meta:
        model = DeveloperProfile
        fields = [
            "handle",
            "display_name",
            "bio",
            "website_url",
            "github_url",
            "location",
            "avatar",
            "is_public",
        ]
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["technology_names"].initial = ", ".join(
                self.instance.technologies.values_list("name", flat=True)
            )
        self.fields["handle"].help_text = (
            "This becomes your public profile address when your profile is public."
        )

    def clean_handle(self):
        handle = self.cleaned_data["handle"]
        return handle or None

    def clean_website_url(self):
        return _validate_public_url(self.cleaned_data["website_url"])

    def clean_github_url(self):
        return _validate_public_url(
            self.cleaned_data["github_url"],
            allowed_hosts={"github.com", "www.github.com"},
        )

    def clean_technology_names(self):
        value = self.cleaned_data["technology_names"]
        try:
            return parse_technology_names(value)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("is_public") and not cleaned_data.get("handle"):
            self.add_error("handle", "Choose a handle before making your profile public.")
        if (
            self.instance.pk
            and not cleaned_data.get("is_public")
            and ProjectPublication.objects.filter(
                project__owner=self.instance.user,
                publication_status=ProjectPublication.PublicationStatus.PUBLISHED
            ).exists()
        ):
            self.add_error(
                "is_public",
                "Unpublish your Community projects before making your profile private.",
            )
        return cleaned_data

    def save(self, commit=True):
        profile = super().save(commit=commit)
        if commit:
            self.assign_technologies(profile)
        return profile

    def assign_technologies(self, profile=None):
        profile = profile or self.instance
        profile.technologies.set(
            get_or_create_technologies(self.cleaned_data["technology_names"])
        )


class ProjectPublicationForm(forms.ModelForm):
    technology_names = forms.CharField(
        required=False,
        label="Technologies",
        help_text="Separate up to 10 technologies with commas.",
    )

    class Meta:
        model = ProjectPublication
        fields = [
            "title",
            "slug",
            "short_description",
            "description",
            "website_url",
            "cover_image",
            "category",
            "project_status",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 8}),
            "short_description": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(is_active=True)
        self.fields["category"].required = False
        if self.instance.pk:
            self.fields["technology_names"].initial = ", ".join(
                self.instance.technologies.values_list("name", flat=True)
            )

    def clean_website_url(self):
        return _validate_public_url(self.cleaned_data["website_url"])

    def clean_technology_names(self):
        value = self.cleaned_data["technology_names"]
        try:
            return parse_technology_names(value)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

    def clean_slug(self):
        slug = self.cleaned_data["slug"]
        duplicates = ProjectPublication.objects.filter(slug=slug)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise ValidationError("This Community project URL is already in use.")
        return slug

    def save(self, commit=True):
        publication = super().save(commit=commit)
        if commit:
            self.assign_technologies(publication)
        return publication

    def assign_technologies(self, publication=None):
        publication = publication or self.instance
        publication.technologies.set(
            get_or_create_technologies(self.cleaned_data["technology_names"])
        )


class ProjectReportForm(forms.ModelForm):
    class Meta:
        model = ProjectReport
        fields = ["reason", "details"]
        widgets = {
            "details": forms.Textarea(
                attrs={
                    "rows": 4,
                    "maxlength": 600,
                    "placeholder": "Add any context that will help moderators review this project.",
                }
            ),
        }


class ProjectDirectoryForm(forms.Form):
    q = forms.CharField(
        required=False,
        max_length=100,
        label="Search projects",
        strip=True,
    )
    category = forms.ChoiceField(required=False, label="Category")
    technology = forms.ChoiceField(required=False, label="Technology")
    status = forms.ChoiceField(required=False, label="Project status")
    sort = forms.ChoiceField(required=False, label="Sort by", initial="recent")

    def __init__(self, *args, include_popular=False, **kwargs):
        super().__init__(*args, **kwargs)
        categories = (
            Category.objects.filter(
                is_active=True,
                publications__publication_status=(
                    ProjectPublication.PublicationStatus.PUBLISHED
                ),
                publications__project__owner__isnull=False,
                publications__project__owner__community_profile__is_public=True,
            )
            .distinct()
            .order_by("name")
        )
        technologies = (
            Technology.objects.filter(
                publications__publication_status=(
                    ProjectPublication.PublicationStatus.PUBLISHED
                ),
                publications__project__owner__community_profile__is_public=True,
                publications__project__owner__isnull=False,
            )
            .distinct()
            .order_by("name")
        )
        self.fields["category"].choices = [
            ("", "All categories"),
            *((category.slug, category.name) for category in categories),
        ]
        self.fields["technology"].choices = [
            ("", "All technologies"),
            *((technology.slug, technology.name) for technology in technologies),
        ]
        self.fields["status"].choices = [
            ("", "Any status"),
            *ProjectPublication.ProjectStatus.choices,
        ]
        sort_choices = [
            ("recent", "Recently published"),
            ("updated", "Recently updated"),
        ]
        if include_popular:
            sort_choices.append(("popular", "Most supported"))
        self.fields["sort"].choices = sort_choices
