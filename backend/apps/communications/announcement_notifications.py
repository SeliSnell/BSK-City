from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from apps.tenancies.models import Tenancy, TenancyStatus
from apps.tenants.models import TenantStatus

from .models import AnnouncementAudienceType, NotificationCategory
from .notification_service import create_notification


def notify_announcement_recipients(announcement):
    today = timezone.localdate()
    tenancies = Tenancy.objects.filter(
        organization=announcement.organization,
        organization__is_active=True,
        organization__is_deleted=False,
        status=TenancyStatus.ACTIVE,
        start_date__lte=today,
        is_deleted=False,
        tenant__status=TenantStatus.ACTIVE,
        tenant__is_deleted=False,
        tenant__user__isnull=False,
        tenant__user__is_active=True,
        property__organization=announcement.organization,
        property__is_deleted=False,
    ).filter(Q(end_date__isnull=True) | Q(end_date__gte=today))

    if announcement.audience_type == AnnouncementAudienceType.ESTATE:
        tenancies = tenancies.filter(property__estate_id=announcement.estate_id)
    elif announcement.audience_type == AnnouncementAudienceType.BUILDING:
        tenancies = tenancies.filter(property__building_id=announcement.building_id)
    elif announcement.audience_type == AnnouncementAudienceType.PROPERTY:
        tenancies = tenancies.filter(property_id=announcement.property_id)
    elif announcement.audience_type == AnnouncementAudienceType.SELECTED_TENANTS:
        tenancies = tenancies.filter(tenant_id__in=announcement.target_tenants.values("id"))

    user_ids = tenancies.values_list("tenant__user_id", flat=True).distinct()
    recipients = get_user_model().objects.filter(pk__in=user_ids, is_active=True)
    for user in recipients.iterator():
        create_notification(
            organization=announcement.organization,
            user=user,
            category=NotificationCategory.ANNOUNCEMENTS,
            title=announcement.title,
            message=announcement.body,
            action_url="/announcements",
            dedupe_key=f"announcement:{announcement.id}",
        )
