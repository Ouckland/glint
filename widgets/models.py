import uuid

from django.core.exceptions import ValidationError
from django.db import models

from projects.models import Project


class WidgetConfig(models.Model):
    class Position(models.TextChoices):
        INLINE = "inline", "Inline"
        FLOATING = "floating", "Floating"

    class Theme(models.TextChoices):
        LIGHT = "light", "Light"
        DARK = "dark", "Dark"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="widgets",
    )
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    position = models.CharField(
        max_length=8,
        choices=Position.choices,
        default=Position.INLINE,
    )
    theme = models.CharField(
        max_length=5,
        choices=Theme.choices,
        default=Theme.LIGHT,
    )
    message = models.CharField(max_length=255, default="Enjoying this project?")
    button_label = models.CharField(max_length=80, default="Star on GitHub")
    show_star_count = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()
        if self.project_id and not self.project.repository_url:
            raise ValidationError(
                {"project": "Widgets require a linked GitHub repository."}
            )
        if not self.message.strip():
            raise ValidationError({"message": "Message cannot be blank."})
        if not self.button_label.strip():
            raise ValidationError({"button_label": "Button label cannot be blank."})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.project.name} ({self.public_id})"


class WidgetEvent(models.Model):
    class EventType(models.TextChoices):
        IMPRESSION = "impression", "Impression"
        CLICK = "click", "Click"

    widget = models.ForeignKey(
        WidgetConfig,
        on_delete=models.CASCADE,
        related_name="events",
    )
    event_type = models.CharField(
        max_length=10,
        choices=EventType.choices,
    )
    origin_domain = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["widget", "created_at"],
                name="widgets_wid_widget__43a140_idx",
            ),
        ]

    def __str__(self):
        return f"{self.widget.public_id}: {self.event_type}"
