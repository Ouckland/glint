import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("widgets", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="WidgetEvent",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "event_type",
                    models.CharField(
                        choices=[
                            ("impression", "Impression"),
                            ("click", "Click"),
                        ],
                        max_length=10,
                    ),
                ),
                ("origin_domain", models.CharField(max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "widget",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="events",
                        to="widgets.widgetconfig",
                    ),
                ),
            ],
            options={
                "indexes": [
                    models.Index(
                        fields=["widget", "created_at"],
                        name="widgets_wid_widget__43a140_idx",
                    )
                ],
            },
        ),
    ]
