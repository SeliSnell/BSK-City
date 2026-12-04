from collections import defaultdict
from decimal import Decimal

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.finances.balances import get_charge_balance_queryset, get_tenancy_balance_rows
from apps.finances.models import Charge, Payment, PaymentStatus
from apps.communications.resident import get_resident_announcement_queryset
from apps.tenancies.models import Tenancy, TenancyStatus

from .models import Tenant


def build_resident_dashboard_data(user, organization):
    tenants = Tenant.objects.filter(
        user=user,
        organization=organization,
        organization__is_active=True,
        organization__is_deleted=False,
        is_deleted=False,
    )
    tenant_ids = list(tenants.values_list("id", flat=True))
    if not tenant_ids:
        raise PermissionDenied(
            "Your resident account is not linked to a tenant profile in this organization."
        )

    today = timezone.localdate()
    tenancies = list(
        Tenancy.objects.filter(
            organization=organization,
            organization__is_active=True,
            organization__is_deleted=False,
            tenant_id__in=tenant_ids,
            tenant__is_deleted=False,
            is_deleted=False,
            property__organization=organization,
            property__organization__is_active=True,
            property__organization__is_deleted=False,
            property__is_deleted=False,
        )
        .select_related("property", "property_unit")
        .order_by("-start_date", "id")
    )
    tenancy_ids = [tenancy.id for tenancy in tenancies]
    active_tenancies = [
        tenancy
        for tenancy in tenancies
        if tenancy.status == TenancyStatus.ACTIVE
        and tenancy.start_date <= today
        and (tenancy.end_date is None or tenancy.end_date >= today)
    ]

    current_tenancy = active_tenancies[0] if active_tenancies else None
    current_property = None
    if current_tenancy:
        property_record = current_tenancy.property
        current_property = {
            "name": property_record.property_name,
            "reference": property_record.property_reference,
            "address": property_record.address,
            "city": property_record.city,
            "region": property_record.region,
            "unit_name": (
                current_tenancy.property_unit.unit_name
                if current_tenancy.property_unit
                else None
            ),
            "tenancy_reference": current_tenancy.agreement_reference,
        }

    balances_by_currency = defaultdict(lambda: Decimal("0.00"))
    for tenancy in tenancies:
        balances_by_currency[tenancy.currency] += Decimal("0.00")
    for row in get_tenancy_balance_rows(
        organization.id,
        tenant_ids=tenant_ids,
    ):
        balances_by_currency[row["currency"]] += row["outstanding_balance"]

    next_payment = None
    active_tenancy_ids = [tenancy.id for tenancy in active_tenancies]
    if active_tenancy_ids:
        charge = (
            get_charge_balance_queryset(organization.id)
            .filter(
                tenancy_id__in=active_tenancy_ids,
                outstanding_balance__gt=0,
            )
            .order_by("due_date", "created_at", "id")
            .first()
        )
        if charge:
            next_payment = {
                "charge_type": charge.charge_type,
                "description": charge.description or charge.get_charge_type_display(),
                "due_date": charge.due_date.isoformat(),
                "amount_due": str(charge.outstanding_balance),
                "currency": charge.currency,
                "is_overdue": charge.due_date < today,
            }

    recent_activity = []
    charges = Charge.objects.filter(
        organization=organization,
        tenancy_id__in=tenancy_ids,
        is_deleted=False,
    ).order_by("-created_at", "id")[:5]
    for charge in charges:
        recent_activity.append(
            {
                "id": f"charge-{charge.id}",
                "type": "charge",
                "title": "Charge issued",
                "detail": charge.description or charge.get_charge_type_display(),
                "occurred_at": charge.created_at,
                "amount": str(charge.amount),
                "currency": charge.currency,
            }
        )

    payments = Payment.objects.filter(
        organization=organization,
        organization__is_active=True,
        organization__is_deleted=False,
        tenant_id__in=tenant_ids,
        tenancy_id__in=tenancy_ids,
        payment_status=PaymentStatus.COMPLETED,
    ).order_by("-created_at", "id")[:5]
    for payment in payments:
        recent_activity.append(
            {
                "id": f"payment-{payment.id}",
                "type": "payment",
                "title": "Payment received",
                "detail": payment.payment_reference,
                "occurred_at": payment.created_at,
                "amount": str(payment.amount),
                "currency": payment.currency,
            }
        )

    recent_activity.sort(key=lambda activity: activity["occurred_at"], reverse=True)
    return {
        "current_property": current_property,
        "next_payment": next_payment,
        "outstanding_balances": [
            {"currency": currency, "amount": str(amount)}
            for currency, amount in sorted(balances_by_currency.items())
        ],
        "recent_activity": recent_activity[:5],
        "announcement_count": get_resident_announcement_queryset(
            user,
            organization,
        ).filter(is_read=False).count(),
    }
