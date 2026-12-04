import logging

from celery import shared_task
from django.db.models import Q
from django.utils import timezone

from apps.communications.models import NotificationCategory
from apps.communications.notification_service import create_notification
from apps.organizations.models import Organization
from apps.tenancies.models import Tenancy, TenancyStatus
from apps.tenants.models import TenantStatus
from .balances import get_charge_balance_queryset
from .models import ChargeType
from .services import RentScheduleGenerationError, generate_rent_schedule


logger = logging.getLogger(__name__)


@shared_task
def generate_active_rent_schedules():
    """Idempotently fill rent schedules for active fixed and open-ended leases."""
    processed_count = 0
    created_count = 0
    errors = []
    tenancies = Tenancy.objects.filter(
        status=TenancyStatus.ACTIVE,
        is_deleted=False,
        organization__is_active=True,
        organization__is_deleted=False,
    ).select_related("organization").order_by("start_date", "id")

    for tenancy in tenancies.iterator():
        try:
            result = generate_rent_schedule(tenancy)
        except RentScheduleGenerationError as exc:
            error = {
                "tenancy_id": str(tenancy.id),
                "message": exc.message,
                "errors": exc.errors,
            }
            errors.append(error)
            logger.warning(
                "Could not generate rent schedule for tenancy %s: %s",
                tenancy.id,
                exc.message,
            )
            continue

        processed_count += 1
        created_count += result.created_count

    return {
        "processed_count": processed_count,
        "created_count": created_count,
        "errors": errors,
    }


@shared_task
def notify_due_rent_charges():
    """Notify active residents once when an unpaid rent charge becomes due."""
    today = timezone.localdate()
    processed_count = 0
    organizations = Organization.objects.filter(
        is_active=True,
        is_deleted=False,
    )
    for organization in organizations.iterator():
        due_charges = (
            get_charge_balance_queryset(organization.id)
            .filter(
                charge_type=ChargeType.RENT,
                due_date__lte=today,
                outstanding_balance__gt=0,
                tenancy__status=TenancyStatus.ACTIVE,
                tenancy__start_date__lte=today,
                tenancy__tenant__status=TenantStatus.ACTIVE,
                tenancy__tenant__user__isnull=False,
                tenancy__tenant__user__is_active=True,
            )
            .filter(
                Q(tenancy__end_date__isnull=True)
                | Q(tenancy__end_date__gte=today)
            )
            .select_related("organization", "tenancy__tenant__user")
        )
        for charge in due_charges.iterator():
            tenant_user = charge.tenancy.tenant.user
            due_description = charge.description or "Rent charge"
            if charge.due_date < today:
                title = "Rent payment overdue"
                message = (
                    f"{due_description} was due on {charge.due_date.isoformat()}. "
                    f"Outstanding balance: {charge.outstanding_balance} {charge.currency}."
                )
            else:
                title = "Rent payment due today"
                message = (
                    f"{due_description} is due today. "
                    f"Outstanding balance: {charge.outstanding_balance} {charge.currency}."
                )
            create_notification(
                organization=charge.organization,
                user=tenant_user,
                category=NotificationCategory.RENT_DUE,
                title=title,
                message=message,
                action_url="/payments",
                dedupe_key=f"rent-due:{charge.id}",
            )
            processed_count += 1

    return {"processed_count": processed_count}
