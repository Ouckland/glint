from pathlib import Path
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models import Q
from django.utils.text import slugify

from community.validators import validate_community_image
from projects.models import Project


IMAGE_EXTENSIONS = ["jpg", "jpeg", "png", "webp"]


def profile_avatar_upload_to(instance, filename):
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in IMAGE_EXTENSIONS:
        extension = "jpg"
    return f"avatars/{uuid.uuid4().hex}.{extension}"


def project_cover_upload_to(instance, filename):
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in IMAGE_EXTENSIONS:
        extension = "jpg"
    return f"project-covers/{uuid.uuid4().hex}.{extension}"


class Technology(models.Model):
    name = models.CharField(max_length=60)
    slug = models.SlugField(max_length=80, unique=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:80] or f"technology-{uuid.uuid4().hex[:8]}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=100, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:100] or f"category-{uuid.uuid4().hex[:8]}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class DeveloperProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_profile",
    )
    handle = models.SlugField(max_length=40, unique=True, null=True, blank=True)
    display_name = models.CharField(max_length=80, blank=True)
    bio = models.CharField(max_length=600, blank=True)
    website_url = models.URLField(max_length=500, blank=True)
    github_url = models.URLField(max_length=500, blank=True)
    location = models.CharField(max_length=100, blank=True)
    avatar = models.ImageField(
        upload_to=profile_avatar_upload_to,
        blank=True,
        validators=[
            FileExtensionValidator(IMAGE_EXTENSIONS),
            validate_community_image,
        ],
    )
    is_public = models.BooleanField(default=False)
    technologies = models.ManyToManyField(
        Technology,
        blank=True,
        related_name="developers",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(is_public=False)
                | (Q(handle__isnull=False) & ~Q(handle="")),
                name="community_public_profile_has_handle",
            ),
        ]

    def clean(self):
        super().clean()
        if self.is_public and not self.handle:
            raise ValidationError({"handle": "Choose a public profile handle first."})

    def __str__(self):
        return self.display_name or self.handle or self.user.username


class ProjectPublication(models.Model):
    class PublicationStatus(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        UNPUBLISHED = "unpublished", "Unpublished"

    class ProjectStatus(models.TextChoices):
        BUILDING = "building", "Building"
        LAUNCHED = "launched", "Launched"
        ARCHIVED = "archived", "Archived"

    project = models.OneToOneField(
        Project,
        on_delete=models.CASCADE,
        related_name="community_publication",
    )
    title = models.CharField(max_length=120)
    slug = models.SlugField(max_length=160, unique=True)
    short_description = models.CharField(max_length=240)
    description = models.TextField(blank=True)
    website_url = models.URLField(max_length=500, blank=True)
    cover_image = models.ImageField(
        upload_to=project_cover_upload_to,
        blank=True,
        validators=[
            FileExtensionValidator(IMAGE_EXTENSIONS),
            validate_community_image,
        ],
    )
    category = models.ForeignKey(
        Category,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="publications",
    )
    technologies = models.ManyToManyField(
        Technology,
        blank=True,
        related_name="publications",
    )
    project_status = models.CharField(
        max_length=10,
        choices=ProjectStatus.choices,
        default=ProjectStatus.BUILDING,
    )
    publication_status = models.CharField(
        max_length=11,
        choices=PublicationStatus.choices,
        default=PublicationStatus.DRAFT,
    )
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-updated_at"]
        indexes = [
            models.Index(
                fields=["publication_status", "-published_at"],
                name="community_pub_status_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if not self.project_id:
            return
        project = self.project
        if project.owner_id is None:
            raise ValidationError(
                {"project": "Only projects with an account owner can be published."}
            )
        if self.publication_status == self.PublicationStatus.PUBLISHED:
            has_public_profile = DeveloperProfile.objects.filter(
                user_id=project.owner_id,
                is_public=True,
            ).exclude(handle__isnull=True).exclude(handle="").exists()
            if not has_public_profile:
                raise ValidationError(
                    {
                        "publication_status": (
                            "Make your developer profile public before publishing."
                        )
                    }
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


def _validate_publication_for_engagement(publication):
    if publication.publication_status != ProjectPublication.PublicationStatus.PUBLISHED:
        raise ValidationError(
            {"publication": "Only published projects can be interacted with."}
        )
    owner_id = publication.project.owner_id
    has_public_profile = DeveloperProfile.objects.filter(
        user_id=owner_id,
        is_public=True,
    ).exclude(handle__isnull=True).exclude(handle="").exists()
    if not has_public_profile:
        raise ValidationError(
            {"publication": "Only projects from public developer profiles can be interacted with."}
        )


class ProjectLike(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_likes",
    )
    publication = models.ForeignKey(
        ProjectPublication,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "publication"],
                name="community_like_unique",
            ),
        ]

    def clean(self):
        super().clean()
        if not self.user_id or not self.publication_id:
            return
        _validate_publication_for_engagement(self.publication)
        if self.publication.project.owner_id == self.user_id:
            raise ValidationError(
                {"publication": "You cannot support your own project."}
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class ProjectBookmark(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_bookmarks",
    )
    publication = models.ForeignKey(
        ProjectPublication,
        on_delete=models.CASCADE,
        related_name="bookmarks",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "publication"],
                name="community_bookmark_unique",
            ),
        ]

    def clean(self):
        super().clean()
        if self.publication_id:
            _validate_publication_for_engagement(self.publication)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class CommunityNotification(models.Model):
    class NotificationType(models.TextChoices):
        PROJECT_SUPPORT = "project_support", "Project support"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_notifications_sent",
    )
    publication = models.ForeignKey(
        ProjectPublication,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=32,
        choices=NotificationType.choices,
        default=NotificationType.PROJECT_SUPPORT,
    )
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "actor", "publication", "notification_type"],
                name="community_notification_unique",
            ),
        ]


class ProjectReport(models.Model):
    class Reason(models.TextChoices):
        SPAM = "spam", "Spam or misleading"
        UNSAFE = "unsafe", "Unsafe or harmful"
        COPYRIGHT = "copyright", "Copyright or impersonation"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        REVIEWED = "reviewed", "Reviewed"
        DISMISSED = "dismissed", "Dismissed"
        ACTIONED = "actioned", "Actioned"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_project_reports",
    )
    publication = models.ForeignKey(
        ProjectPublication,
        on_delete=models.CASCADE,
        related_name="reports",
    )
    reason = models.CharField(max_length=16, choices=Reason.choices)
    details = models.CharField(max_length=600, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    moderator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="community_project_reports_resolved",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="community_report_status_idx"),
        ]
