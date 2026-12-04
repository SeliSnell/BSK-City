from django.db.models import Exists, OuterRef, Q, Subquery
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.tenancies.models import Tenancy, TenancyStatus
from apps.tenants.models import Tenant, TenantStatus

from .models import (
    Announcement,
    AnnouncementAudienceType,
    AnnouncementRead,
    AnnouncementStatus,
)


def get_resident_announcement_queryset(user, organization):
    tenant_ids = Tenant.objects.filter(
        user=user,
        organization=organization,
        status=TenantStatus.ACTIVE,
        is_deleted=False,
        organization__is_active=True,
        organization__is_deleted=False,
    ).values_list("id", flat=True)
    if not tenant_ids.exists():
        raise PermissionDenied(
            "Your resident account is not linked to an active tenant profile in this organization."
        )

    today = timezone.localdate()
    current_tenancies = Tenancy.objects.filter(
        organization=organization,
        tenant_id__in=tenant_ids,
        tenant__status=TenantStatus.ACTIVE,
        tenant__is_deleted=False,
        status=TenancyStatus.ACTIVE,
        start_date__lte=today,
        is_deleted=False,
        organization__is_active=True,
        organization__is_deleted=False,
        property__organization=organization,
        property__is_deleted=False,
    ).filter(Q(end_date__isnull=True) | Q(end_date__gte=today))

    reads = AnnouncementRead.objects.filter(
        announcement_id=OuterRef("pk"),
        user=user,
    )
    return (
        Announcement.objects.filter(
            organization=organization,
            organization__is_active=True,
            organization__is_deleted=False,
            status=AnnouncementStatus.PUBLISHED,
            published_at__lte=timezone.now(),
            is_deleted=False,
        )
        .filter(
            Q(audience_type=AnnouncementAudienceType.ALL_RESIDENTS)
            | Q(
                audience_type=AnnouncementAudienceType.ESTATE,
                estate_id__in=current_tenancies.values("property__estate_id"),
            )
            | Q(
                audience_type=AnnouncementAudienceType.BUILDING,
                building_id__in=current_tenancies.values("property__building_id"),
            )
            | Q(
                audience_type=AnnouncementAudienceType.PROPERTY,
                property_id__in=current_tenancies.values("property_id"),
            )
            | Q(
                audience_type=AnnouncementAudienceType.SELECTED_TENANTS,
                target_tenants__id__in=current_tenancies.values("tenant_id"),
            )
        )
        .annotate(
            is_read=Exists(reads),
            read_at=Subquery(reads.values("read_at")[:1]),
        )
        .select_related("estate", "building", "property")
        .distinct()
        .order_by("-published_at", "id")
    )
