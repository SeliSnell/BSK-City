from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.finances.balances import get_tenancy_balance_rows
from apps.finances.models import Charge, ChargeType, Payment, PaymentStatus
from apps.organizations.models import Organization
from apps.properties.models import (
    Estate,
    Property,
    PropertyOccupancyStatus,
    PropertyUnit,
)
from apps.tenancies.models import Tenancy, TenancyStatus
from apps.maintenance.models import MaintenanceRequest, MaintenanceRequestStatus
from apps.maintenance.models import WorkOrder, WorkOrderStatus


TENANCY_EXPIRY_WINDOW_DAYS = 30
ZERO_AMOUNT = Decimal("0.00")


def build_dashboard_stats(
    organization: Organization,
    *,
    today=None,
    can_view_financials=True,
    estate_id=None,
    property_type=None,
    tenancy_status=None,
    date_from=None,
    date_to=None,
):
    today = today or timezone.localdate()
    period_start = date_from or today.replace(day=1)
    period_end = date_to or today
    expiry_start = date_from or today
    expiry_end = date_to or today + timedelta(days=TENANCY_EXPIRY_WINDOW_DAYS)
    active_organization = {
        "organization_id": organization.id,
        "organization__is_active": True,
        "organization__is_deleted": False,
    }

    estates = Estate.objects.filter(
        **active_organization,
        is_deleted=False,
    )

    properties = Property.objects.filter(
        **active_organization,
        is_deleted=False,
    )
    if estate_id:
        properties = properties.filter(estate_id=estate_id)
        estates = estates.filter(pk=estate_id)
    if property_type:
        properties = properties.filter(property_type=property_type)
        estates = estates.filter(properties__in=properties).distinct()
    estates_count = estates.count()
    property_counts = properties.aggregate(
        total=Count("id"),
        occupied=Count(
            "id",
            filter=Q(occupancy_status=PropertyOccupancyStatus.OCCUPIED),
        ),
        vacant=Count(
            "id",
            filter=Q(occupancy_status=PropertyOccupancyStatus.VACANT),
        ),
    )

    units = PropertyUnit.objects.filter(
        property__in=properties,
        is_deleted=False,
    )
    unit_counts = units.aggregate(
        total=Count("id"),
        occupied=Count(
            "id",
            filter=Q(occupancy_status=PropertyOccupancyStatus.OCCUPIED),
        ),
        vacant=Count(
            "id",
            filter=Q(occupancy_status=PropertyOccupancyStatus.VACANT),
        ),
    )

    tenancies = Tenancy.objects.filter(
        **active_organization,
        is_deleted=False,
        tenant__is_deleted=False,
        property__is_deleted=False,
        property__in=properties,
    )
    if tenancy_status:
        tenancies = tenancies.filter(status=tenancy_status)
    tenancy_counts = tenancies.aggregate(
        active=Count("id", filter=Q(status=TenancyStatus.ACTIVE)),
        expiring=Count(
            "id",
            filter=Q(
                status=TenancyStatus.ACTIVE,
                end_date__gte=expiry_start,
                end_date__lte=expiry_end,
            ),
        ),
    )
    matching_tenancies = (
        tenancies.count()
        if tenancy_status
        else tenancy_counts["active"]
    )

    financials_by_currency = None
    if can_view_financials:
        currency_totals = defaultdict(
            lambda: {
                "rent_billed": ZERO_AMOUNT,
                "payments_received": ZERO_AMOUNT,
                "outstanding_balance": ZERO_AMOUNT,
            }
        )
        currency_totals[organization.currency]

        rent_billed = (
            Charge.objects.filter(
                **active_organization,
                is_deleted=False,
                tenancy__is_deleted=False,
                tenancy__tenant__is_deleted=False,
                tenancy__property__is_deleted=False,
                tenancy_id__in=tenancies.values("id"),
                charge_type=ChargeType.RENT,
                due_date__gte=period_start,
                due_date__lte=period_end,
            )
            .values("currency")
            .annotate(total=Sum("amount"))
        )
        for row in rent_billed:
            currency_totals[row["currency"]]["rent_billed"] = row["total"] or ZERO_AMOUNT

        payments_received = (
            Payment.objects.filter(
                **active_organization,
                payment_status=PaymentStatus.COMPLETED,
                payment_date__gte=period_start,
                payment_date__lte=period_end,
                tenant__is_deleted=False,
                tenancy__is_deleted=False,
                tenancy__property__is_deleted=False,
                tenancy_id__in=tenancies.values("id"),
            )
            .values("currency")
            .annotate(total=Sum("amount"))
        )
        for row in payments_received:
            currency_totals[row["currency"]]["payments_received"] = (
                row["total"] or ZERO_AMOUNT
            )

        matching_tenancy_ids = set(tenancies.values_list("id", flat=True))
        for row in get_tenancy_balance_rows(organization.id):
            if row["tenancy_id"] not in matching_tenancy_ids:
                continue
            currency_totals[row["currency"]]["outstanding_balance"] += (
                row["outstanding_balance"]
            )

        financials_by_currency = [
            {"currency": currency, **totals}
            for currency, totals in sorted(currency_totals.items())
        ]

    return {
        "as_of_date": today,
        "financial_period_start": period_start,
        "financial_period_end": period_end,
        "tenancy_expiry_window_days": TENANCY_EXPIRY_WINDOW_DAYS,
        "total_estates": estates_count,
        "total_properties": property_counts["total"],
        "occupied_properties": property_counts["occupied"],
        "vacant_properties": property_counts["vacant"],
        "total_units": unit_counts["total"],
        "occupied_units": unit_counts["occupied"],
        "vacant_units": unit_counts["vacant"],
        "active_tenancies": tenancy_counts["active"],
        "matching_tenancies": matching_tenancies,
        "expiring_tenancies": tenancy_counts["expiring"],
        "financial_metrics_available": can_view_financials,
        "financials_by_currency": financials_by_currency,
        "maintenance_tracking_available": False,
        "open_maintenance_requests": None,
        "completed_maintenance_requests": None,
    }


def build_operations_dashboard_stats(organization, *, today=None):
    today = today or timezone.localdate()
    aged_cutoff = timezone.now() - timedelta(days=7)

    open_statuses = [
        MaintenanceRequestStatus.SUBMITTED,
        MaintenanceRequestStatus.UNDER_REVIEW,
        MaintenanceRequestStatus.APPROVED,
        MaintenanceRequestStatus.ASSIGNED,
        MaintenanceRequestStatus.IN_PROGRESS,
        MaintenanceRequestStatus.ON_HOLD,
        MaintenanceRequestStatus.REOPENED,
    ]
    completed_statuses = [
        MaintenanceRequestStatus.COMPLETED,
        MaintenanceRequestStatus.CONFIRMED,
    ]

    requests = MaintenanceRequest.objects.filter(
        organization=organization,
        organization__is_active=True,
        organization__is_deleted=False,
        is_deleted=False,
    ).select_related(
        "property",
        "property_unit",
        "tenant",
        "tenancy",
    )
    open_requests = requests.filter(status__in=open_statuses)
    completed_requests = requests.filter(status__in=completed_statuses)
    status_counts = dict(
        open_requests.values("status").annotate(count=Count("id")).values_list(
            "status",
            "count",
        )
    )

    recent_requests = [
        {
            "id": record.id,
            "category": record.category,
            "category_display": record.get_category_display(),
            "property_name": record.property.property_name,
            "property_unit_name": (
                record.property_unit.unit_name
                if record.property_unit_id
                else None
            ),
            "tenant_name": (
                f"{record.tenant.first_name} {record.tenant.last_name}".strip()
            ),
            "status": record.status,
            "status_display": record.get_status_display(),
            "description": record.description,
            "created_at": record.created_at,
        }
        for record in open_requests[:8]
    ]

    return {
        "as_of_date": today,
        "open_maintenance_requests": open_requests.count(),
        "urgent_maintenance_requests": open_requests.filter(
            created_at__lte=aged_cutoff,
        ).count(),
        "submitted_maintenance_requests": status_counts.get(
            MaintenanceRequestStatus.SUBMITTED,
            0,
        ),
        "under_review_maintenance_requests": status_counts.get(
            MaintenanceRequestStatus.UNDER_REVIEW,
            0,
        ),
        "in_progress_maintenance_requests": status_counts.get(
            MaintenanceRequestStatus.IN_PROGRESS,
            0,
        ),
        "completed_maintenance_requests": completed_requests.count(),
        "rejected_maintenance_requests": requests.filter(
            status=MaintenanceRequestStatus.REJECTED,
        ).count(),
        "upcoming_inspections": None,
        "overdue_work_orders": WorkOrder.objects.filter(
            organization=organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
            scheduled_date__lt=today,
            status__in=[
                WorkOrderStatus.DRAFT,
                WorkOrderStatus.SCHEDULED,
                WorkOrderStatus.IN_PROGRESS,
                WorkOrderStatus.ON_HOLD,
            ],
        ).count(),
        "contractor_activity": None,
        "recent_maintenance_requests": recent_requests,
    }
