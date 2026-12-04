from decimal import Decimal

from django.db.models import DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce

from apps.tenancies.models import Tenancy
from .models import Charge, PaymentAllocation, PaymentStatus


MONEY_FIELD = DecimalField(max_digits=20, decimal_places=2)
ZERO_AMOUNT = Value(Decimal("0.00"), output_field=MONEY_FIELD)


def get_charge_balance_queryset(organization_id):
    return (
        Charge.objects.select_related(
            "tenancy",
            "tenancy__tenant",
            "tenancy__property",
        )
        .filter(
            organization_id=organization_id,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
            tenancy__is_deleted=False,
            tenancy__tenant__is_deleted=False,
            tenancy__property__is_deleted=False,
        )
        .annotate(
            amount_paid=Coalesce(
                Sum(
                    "allocations__allocated_amount",
                    filter=Q(
                        allocations__payment__payment_status=PaymentStatus.COMPLETED
                    ),
                ),
                ZERO_AMOUNT,
                output_field=MONEY_FIELD,
            )
        )
        .annotate(outstanding_balance=F("amount") - F("amount_paid"))
        .order_by("due_date", "id")
    )


def get_tenancy_balance_rows(
    organization_id,
    *,
    tenancy_id=None,
    tenant_id=None,
    tenant_ids=None,
):
    tenancies = Tenancy.objects.filter(
        organization_id=organization_id,
        organization__is_active=True,
        organization__is_deleted=False,
        is_deleted=False,
        tenant__is_deleted=False,
        property__is_deleted=False,
    ).select_related("tenant")
    if tenancy_id:
        tenancies = tenancies.filter(pk=tenancy_id)
    if tenant_id:
        tenancies = tenancies.filter(tenant_id=tenant_id)
    if tenant_ids is not None:
        tenancies = tenancies.filter(tenant_id__in=tenant_ids)

    tenancy_ids = list(tenancies.values_list("id", flat=True))
    if not tenancy_ids:
        return []

    charged_totals = dict(
        Charge.objects.filter(
            organization_id=organization_id,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
            tenancy_id__in=tenancy_ids,
        )
        .values_list("tenancy_id")
        .annotate(total=Sum("amount"))
        .values_list("tenancy_id", "total")
    )
    paid_totals = dict(
        PaymentAllocation.objects.filter(
            organization_id=organization_id,
            charge__tenancy_id__in=tenancy_ids,
            charge__is_deleted=False,
            payment__payment_status=PaymentStatus.COMPLETED,
        )
        .values_list("charge__tenancy_id")
        .annotate(total=Sum("allocated_amount"))
        .values_list("charge__tenancy_id", "total")
    )

    rows = []
    for tenancy in tenancies:
        amount_charged = charged_totals.get(tenancy.id) or Decimal("0.00")
        amount_paid = paid_totals.get(tenancy.id) or Decimal("0.00")
        rows.append(
            {
                "tenancy_id": tenancy.id,
                "tenancy_reference": tenancy.agreement_reference,
                "tenant_id": tenancy.tenant_id,
                "tenant_reference": tenancy.tenant.tenant_reference,
                "tenant_name": (
                    f"{tenancy.tenant.first_name} {tenancy.tenant.last_name}"
                ).strip(),
                "currency": tenancy.currency,
                "amount_charged": amount_charged,
                "amount_paid": amount_paid,
                "outstanding_balance": amount_charged - amount_paid,
            }
        )
    return rows


def get_tenant_balance_rows(organization_id, *, tenant_id=None):
    tenancy_rows = get_tenancy_balance_rows(
        organization_id,
        tenant_id=tenant_id,
    )
    totals = {}
    for row in tenancy_rows:
        key = (row["tenant_id"], row["currency"])
        tenant_total = totals.setdefault(
            key,
            {
                "tenant_id": row["tenant_id"],
                "tenant_reference": row["tenant_reference"],
                "tenant_name": row["tenant_name"],
                "currency": row["currency"],
                "amount_charged": Decimal("0.00"),
                "amount_paid": Decimal("0.00"),
                "outstanding_balance": Decimal("0.00"),
            },
        )
        tenant_total["amount_charged"] += row["amount_charged"]
        tenant_total["amount_paid"] += row["amount_paid"]
        tenant_total["outstanding_balance"] += row["outstanding_balance"]
    return sorted(
        totals.values(),
        key=lambda row: (row["tenant_name"].casefold(), row["currency"]),
    )
