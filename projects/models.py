import uuid

from django.core.exceptions import ValidationError
from django.db import models

from projects.github import (
    normalize_github_repository_url,
    parse_github_repository_url,
)


class Project(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    repository_url = models.URLField(max_length=500)
    github_owner = models.CharField(max_length=39)
    github_repo = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    language = models.CharField(max_length=100, blank=True)
    star_count = models.PositiveIntegerField(default=0)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["github_owner", "github_repo"],
                name="unique_github_repository",
            )
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        try:
            owner, repository = parse_github_repository_url(self.repository_url)
        except ValueError as exc:
            raise ValidationError({"repository_url": str(exc)}) from exc

        self.repository_url = normalize_github_repository_url(self.repository_url)
        self.github_owner = owner.lower()
        self.github_repo = repository.lower()

    def save(self, *args, **kwargs):
        try:
            owner, repository = parse_github_repository_url(self.repository_url)
        except ValueError as exc:
            raise ValidationError({"repository_url": str(exc)}) from exc

        self.repository_url = normalize_github_repository_url(self.repository_url)
        self.github_owner = owner.lower()
        self.github_repo = repository.lower()
        if self.pk is None:
            self.pk = uuid.uuid4()
        super().save(*args, **kwargs)
