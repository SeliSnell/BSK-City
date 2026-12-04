from django.db import transaction
from django.utils import timezone

from celery import shared_task

from .announcement_notifications import notify_announcement_recipients
from .models import Announcement, AnnouncementStatus


@shared_task
def publish_scheduled_announcements():
    """Publish due announcements; repeated task runs are safe."""
    now = timezone.now()
    due_ids = Announcement.objects.filter(
        status=AnnouncementStatus.SCHEDULED,
        scheduled_at__lte=now,
        is_deleted=False,
        organization__is_active=True,
        organization__is_deleted=False,
    ).values_list("id", flat=True)
    published_count = 0

    for announcement_id in due_ids.iterator():
        with transaction.atomic():
            announcement = (
                Announcement.objects.select_for_update()
                .filter(
                    id=announcement_id,
                    status=AnnouncementStatus.SCHEDULED,
                    scheduled_at__lte=now,
                    is_deleted=False,
                    organization__is_active=True,
                    organization__is_deleted=False,
                )
                .first()
            )
            if not announcement:
                continue
            announcement.status = AnnouncementStatus.PUBLISHED
            announcement.published_at = timezone.now()
            announcement.save(
                update_fields=["status", "published_at", "updated_at"]
            )
            notify_announcement_recipients(announcement)
            published_count += 1

    return {"published_count": published_count}
