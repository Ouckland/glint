from django.conf import settings
from django.db import migrations


def create_unverified_profiles(apps, schema_editor):
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    AccountProfile = apps.get_model("accounts", "AccountProfile")
    existing = AccountProfile.objects.filter(user_id__in=User.objects.values("id"))
    existing_user_ids = set(existing.values_list("user_id", flat=True))
    AccountProfile.objects.bulk_create(
        [
            AccountProfile(user_id=user_id, email_verified=False)
            for user_id in User.objects.exclude(id__in=existing_user_ids).values_list(
                "id", flat=True
            )
        ]
    )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [migrations.RunPython(create_unverified_profiles, migrations.RunPython.noop)]
