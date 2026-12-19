from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from community.models import DeveloperProfile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_community_profile(sender, instance, created, **kwargs):
    if created:
        DeveloperProfile.objects.create(user=instance)
