from collections import defaultdict
from decimal import Decimal

from django.core.paginator import Paginator
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.finances.balances import get_charge_balance_queryset, get_tenancy_balance_rows
from apps.finances.models import Charge, Payment, PaymentReceipt
from apps.tenancies.models import Tenancy

from .models import Tenant


def build_resident_payments_data(
    user,
    organization,
    *,
    charges_page=1,
    payments_page=1,
    page_size=20,
):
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
        ).select_related("property")
    )
    tenancy_ids = [tenancy.id for tenancy in tenancies]

    balances_by_currency = defaultdict(lambda: Decimal("0.00"))
    for tenancy in tenancies:
        balances_by_currency[tenancy.currency] += Decimal("0.00")
    for row in get_tenancy_balance_rows(
        organization.id,
        tenant_ids=tenant_ids,
    ):
        balances_by_currency[row["currency"]] += row["outstanding_balance"]

    charge_queryset = get_charge_balance_queryset(organization.id).filter(
        tenancy_id__in=tenancy_ids,
    ).order_by("due_date", "created_at", "id")
    charge_page = Paginator(charge_queryset, page_size).get_page(charges_page)
    today = timezone.localdate()
    charges = []
    for charge in charge_page.object_list:
        outstanding = max(charge.outstanding_balance, Decimal("0.00"))
        if outstanding == 0:
            charge_status = "PAID"
        elif charge.amount_paid > 0:
            charge_status = "PARTIALLY_PAID"
        elif charge.due_date < today:
            charge_status = "OVERDUE"
        else:
            charge_status = "DUE"
        charges.append(
            {
                "id": str(charge.id),
                "tenancy_reference": charge.tenancy.agreement_reference,
                "property_name": charge.tenancy.property.property_name,
                "charge_type": charge.charge_type,
                "charge_type_display": charge.get_charge_type_display(),
                "description": charge.description,
                "amount": str(charge.amount),
                "amount_paid": str(charge.amount_paid),
                "outstanding_balance": str(outstanding),
                "currency": charge.currency,
                "due_date": charge.due_date.isoformat(),
                "billing_period_start": (
                    charge.billing_period_start.isoformat()
                    if charge.billing_period_start
                    else None
                ),
                "billing_period_end": (
                    charge.billing_period_end.isoformat()
                    if charge.billing_period_end
                    else None
                ),
                "status": charge_status,
            }
        )

    payment_queryset = Payment.objects.filter(
        organization=organization,
        organization__is_active=True,
        organization__is_deleted=False,
        tenant_id__in=tenant_ids,
        tenant__is_deleted=False,
        tenancy_id__in=tenancy_ids,
        tenancy__is_deleted=False,
        tenancy__property__is_deleted=False,
    ).select_related("tenancy", "tenancy__property").order_by(
        "-payment_date",
        "-created_at",
        "id",
    )
    payment_page = Paginator(payment_queryset, page_size).get_page(payments_page)
    page_payment_ids = [payment.id for payment in payment_page.object_list]
    receipts_by_payment = {
        receipt.payment_id: receipt
        for receipt in PaymentReceipt.objects.filter(
            organization=organization,
            payment_id__in=page_payment_ids,
            payment__organization=organization,
            payment__tenant__user=user,
            payment__tenant__organization=organization,
            payment__tenant__is_deleted=False,
            payment__tenancy__is_deleted=False,
            payment__tenancy__property__is_deleted=False,
        )
    }
    payments = []
    for payment in payment_page.object_list:
        receipt = receipts_by_payment.get(payment.id)
        payments.append(
            {
                "id": str(payment.id),
                "payment_reference": payment.payment_reference,
                "tenancy_reference": payment.tenancy.agreement_reference,
                "property_name": payment.tenancy.property.property_name,
                "amount": str(payment.amount),
                "currency": payment.currency,
                "payment_date": payment.payment_date.isoformat(),
                "payment_method": payment.payment_method,
                "payment_method_display": payment.get_payment_method_display(),
                "payment_status": payment.payment_status,
                "payment_status_display": payment.get_payment_status_display(),
                "transaction_reference": payment.transaction_reference,
                "receipt": (
                    {
                        "id": str(receipt.id),
                        "receipt_number": receipt.receipt_number,
                    }
                    if receipt
                    else None
                ),
            }
        )

    return {
        "balances": [
            {"currency": currency, "outstanding_balance": str(amount)}
            for currency, amount in sorted(balances_by_currency.items())
        ],
        "charges": {
            "count": charge_page.paginator.count,
            "page": charge_page.number,
            "total_pages": charge_page.paginator.num_pages,
            "results": charges,
        },
        "payments": {
            "count": payment_page.paginator.count,
            "page": payment_page.number,
            "total_pages": payment_page.paginator.num_pages,
            "results": payments,
        },
    }
