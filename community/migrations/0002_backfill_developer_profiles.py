from django.conf import settings
from django.db import migrations


def create_private_profiles(apps, schema_editor):
    DeveloperProfile = apps.get_model("community", "DeveloperProfile")
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    existing_user_ids = DeveloperProfile.objects.values_list("user_id", flat=True)
    profiles = (
        DeveloperProfile(user_id=user_id)
        for user_id in User.objects.exclude(pk__in=existing_user_ids).values_list(
            "pk",
            flat=True,
        ).iterator()
    )
    DeveloperProfile.objects.bulk_create(profiles, batch_size=500)


class Migration(migrations.Migration):

    dependencies = [
        ("community", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_private_profiles, migrations.RunPython.noop),
    ]
