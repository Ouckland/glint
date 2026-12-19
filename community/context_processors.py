from community.models import CommunityNotification


def community_context(request):
    unread_notification_count = 0
    if request.user.is_authenticated:
        unread_notification_count = CommunityNotification.objects.filter(
            recipient=request.user,
            read_at__isnull=True,
        ).count()
    return {"unread_notification_count": unread_notification_count}
