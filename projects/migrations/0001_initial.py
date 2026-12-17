# Generated for Glint Widget

import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Project",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("name", models.CharField(max_length=255)),
                ("slug", models.SlugField(max_length=255, unique=True)),
                ("repository_url", models.URLField(max_length=500)),
                ("github_owner", models.CharField(max_length=39)),
                ("github_repo", models.CharField(max_length=100)),
                ("description", models.TextField(blank=True)),
                ("language", models.CharField(blank=True, max_length=100)),
                ("star_count", models.PositiveIntegerField(default=0)),
                ("last_synced_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("github_owner", "github_repo"),
                        name="unique_github_repository",
                    )
                ],
            },
        ),
    ]
