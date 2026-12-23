from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse

from .models import CommunityNotification, FeaturePoll, NewsPost


@receiver(post_save, sender=FeaturePoll)
def publish_poll_notification(sender, instance, created, raw=False, **kwargs):
    if not created or raw:
        return
    CommunityNotification.objects.get_or_create(
        source_type=CommunityNotification.TYPE_POLL,
        source_id=instance.pk,
        defaults={
            "title": instance.title,
            "summary": "A new feature poll is available.",
            "priority": CommunityNotification.PRIORITY_NORMAL,
            "target_path": f"{reverse('polls')}#poll-{instance.pk}",
            "published_at": instance.created_at,
        },
    )


@receiver(post_save, sender=NewsPost)
def publish_news_notification(sender, instance, created, raw=False, **kwargs):
    if not created or raw:
        return
    CommunityNotification.objects.get_or_create(
        source_type=CommunityNotification.TYPE_ANNOUNCEMENT,
        source_id=instance.pk,
        defaults={
            "title": instance.title,
            "summary": instance.summary,
            "priority": instance.priority,
            "target_path": reverse("news_detail", args=[instance.pk]),
            "published_at": instance.published_at,
        },
    )
