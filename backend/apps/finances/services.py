import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.tenancies.models import PaymentFrequency, Tenancy, TenancyStatus
from .models import (
    Charge,
    ChargeType,
    Payment,
    PaymentAllocation,
    PaymentReversal,
    PaymentStatus,
)


class RentScheduleGenerationError(Exception):
    def __init__(self, message, errors=None):
        super().__init__(message)
        self.message = message
        self.errors = errors or {}


class PaymentAllocationError(Exception):
    def __init__(self, message, errors=None):
        super().__init__(message)
        self.message = message
        self.errors = errors or {}


class PaymentReversalError(Exception):
    def __init__(self, message, errors=None):
        super().__init__(message)
        self.message = message
        self.errors = errors or {}


@dataclass(frozen=True)
class RentScheduleGenerationResult:
    created_count: int
    existing_count: int
    through_date: date


def _add_months(anchor: date, months: int) -> date:
    month_index = anchor.month - 1 + months
    year = anchor.year + month_index // 12
    month = month_index % 12 + 1
    day = min(anchor.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _period_start(tenancy: Tenancy, period_number: int) -> date:
    frequency = tenancy.payment_frequency
    if frequency == PaymentFrequency.DAILY:
        return tenancy.start_date + timedelta(days=period_number)
    if frequency == PaymentFrequency.WEEKLY:
        return tenancy.start_date + timedelta(weeks=period_number)

    months_per_period = {
        PaymentFrequency.MONTHLY: 1,
        PaymentFrequency.QUARTERLY: 3,
        PaymentFrequency.HALF_YEARLY: 6,
        PaymentFrequency.YEARLY: 12,
    }.get(frequency)
    if months_per_period is None:
        raise RentScheduleGenerationError(
            "Rent schedule generation does not support this payment frequency.",
            errors={
                "payment_frequency": (
                    "CUSTOM frequency requires a custom billing interval before "
                    "rent charges can be generated."
                )
            },
        )
    return _add_months(tenancy.start_date, months_per_period * period_number)


def _period_due_date(tenancy: Tenancy, period_start: date, period_end: date) -> date:
    if tenancy.payment_frequency in {
        PaymentFrequency.DAILY,
        PaymentFrequency.WEEKLY,
    }:
        return period_start

    due_day = min(
        tenancy.payment_due_day,
        calendar.monthrange(period_start.year, period_start.month)[1],
    )
    due_date = date(period_start.year, period_start.month, due_day)
    return min(max(due_date, period_start), period_end)


@transaction.atomic
def generate_rent_schedule(
    tenancy: Tenancy,
    *,
    created_by=None,
    through_date: date = None,
) -> RentScheduleGenerationResult:
    """Create missing rent charges from an active tenancy's terms.

    Fixed-term tenancies are scheduled through their end date. Open-ended
    tenancies are maintained 12 months ahead; callers may pass ``through_date``
    to bound an explicit generation request.
    """
    if tenancy.status != TenancyStatus.ACTIVE:
        raise RentScheduleGenerationError(
            "Rent charges can only be generated for an active tenancy.",
            errors={"status": "Activate the tenancy before generating rent charges."},
        )
    if tenancy.rent_amount is None or tenancy.rent_amount <= Decimal("0"):
        raise RentScheduleGenerationError(
            "Rent charges require a positive rent amount.",
            errors={"rent_amount": "Set a positive rent amount before generation."},
        )
    if tenancy.payment_frequency == PaymentFrequency.CUSTOM:
        raise RentScheduleGenerationError(
            "Rent schedule generation does not support CUSTOM payment frequency.",
            errors={
                "payment_frequency": (
                    "CUSTOM frequency requires a custom billing interval before "
                    "rent charges can be generated."
                )
            },
        )

    if through_date is None:
        if tenancy.end_date:
            schedule_end = tenancy.end_date
        else:
            schedule_anchor = max(tenancy.start_date, timezone.localdate())
            schedule_end = _add_months(schedule_anchor, 12)
    else:
        schedule_end = through_date
        if tenancy.end_date:
            schedule_end = min(schedule_end, tenancy.end_date)

    if schedule_end < tenancy.start_date:
        raise RentScheduleGenerationError(
            "Rent schedule end date cannot be before the tenancy start date.",
            errors={"through_date": "Date must be on or after the tenancy start date."},
        )

    created_count = 0
    existing_count = 0
    period_number = 0
    period_start = tenancy.start_date

    while period_start <= schedule_end:
        next_start = _period_start(tenancy, period_number + 1)
        period_end = next_start - timedelta(days=1)
        if tenancy.end_date:
            period_end = min(period_end, tenancy.end_date)
        due_date = _period_due_date(tenancy, period_start, period_end)

        _, created = Charge.objects.get_or_create(
            organization=tenancy.organization,
            tenancy=tenancy,
            charge_type=ChargeType.RENT,
            billing_period_start=period_start,
            billing_period_end=period_end,
            defaults={
                "description": f"Rent for {period_start.isoformat()} to {period_end.isoformat()}",
                "amount": tenancy.rent_amount,
                "currency": tenancy.currency,
                "due_date": due_date,
                "created_by": created_by,
            },
        )
        if created:
            created_count += 1
        else:
            existing_count += 1

        period_number += 1
        period_start = next_start

    return RentScheduleGenerationResult(
        created_count=created_count,
        existing_count=existing_count,
        through_date=schedule_end,
    )


@transaction.atomic
def allocate_payment(
    *,
    organization_id,
    payment_id,
    charge_id,
    amount: Decimal,
    created_by=None,
) -> PaymentAllocation:
    """Apply part of a completed payment to the remaining balance of a charge."""
    try:
        payment = Payment.objects.select_for_update().get(
            pk=payment_id,
            organization_id=organization_id,
        )
    except Payment.DoesNotExist as exc:
        raise PaymentAllocationError(
            "Payment was not found in the active organization.",
            errors={"payment": "Select a payment from the active organization."},
        ) from exc

    try:
        charge = Charge.objects.select_for_update().get(
            pk=charge_id,
            organization_id=organization_id,
        )
    except Charge.DoesNotExist as exc:
        raise PaymentAllocationError(
            "Charge was not found in the active organization.",
            errors={"charge": "Select a charge from the active organization."},
        ) from exc

    errors = {}
    if payment.payment_status != PaymentStatus.COMPLETED:
        errors["payment"] = "Only completed payments can be allocated."
    if payment.tenancy_id != charge.tenancy_id:
        errors["charge"] = "Payment and charge must belong to the same tenancy."
    if amount <= 0:
        errors["allocated_amount"] = "Allocated amount must be greater than zero."
    if PaymentAllocation.objects.filter(
        payment_id=payment.id,
        charge_id=charge.id,
    ).exists():
        errors["charge"] = (
            "This payment already has an allocation for the selected charge."
        )

    payment_total = PaymentAllocation.objects.filter(
        payment_id=payment.id,
        payment__payment_status=PaymentStatus.COMPLETED,
    ).aggregate(total=Sum("allocated_amount"))["total"] or Decimal("0")
    charge_total = PaymentAllocation.objects.filter(
        charge_id=charge.id,
        payment__payment_status=PaymentStatus.COMPLETED,
    ).aggregate(total=Sum("allocated_amount"))["total"] or Decimal("0")

    if amount > payment.amount - payment_total:
        errors["allocated_amount"] = (
            "Allocation exceeds the payment's remaining amount."
        )
    if amount > charge.amount - charge_total:
        errors["allocated_amount"] = (
            "Allocation exceeds the charge's outstanding balance."
        )
    if errors:
        raise PaymentAllocationError(
            "Payment allocation could not be completed.",
            errors=errors,
        )

    allocation = PaymentAllocation(
        organization_id=organization_id,
        payment=payment,
        charge=charge,
        allocated_amount=amount,
        created_by=created_by,
    )
    try:
        allocation.save()
    except DjangoValidationError as exc:
        raise PaymentAllocationError(
            "Payment allocation could not be completed.",
            errors=exc.message_dict,
        ) from exc
    return allocation


@transaction.atomic
def reverse_payment(
    *,
    organization_id,
    payment_id,
    reason: str,
    reversed_by,
) -> PaymentReversal:
    """Reverse a completed payment and persist its immutable audit record."""
    try:
        payment = Payment.objects.select_for_update().get(
            pk=payment_id,
            organization_id=organization_id,
        )
    except Payment.DoesNotExist as exc:
        raise PaymentReversalError(
            "Payment was not found in the active organization.",
            errors={"payment": "Select a payment from the active organization."},
        ) from exc

    errors = {}
    reason = (reason or "").strip()
    if not reason:
        errors["reason"] = "A reason is required to reverse a payment."
    if payment.payment_status != PaymentStatus.COMPLETED:
        errors["payment"] = "Only completed payments can be reversed."
    if errors:
        raise PaymentReversalError(
            "Payment reversal could not be completed.",
            errors=errors,
        )

    reversal = PaymentReversal(
        organization_id=organization_id,
        payment=payment,
        reason=reason,
        reversed_by=reversed_by,
    )
    try:
        reversal.save()
        payment.payment_status = PaymentStatus.REVERSED
        payment.save(update_fields=["payment_status", "updated_at"])
    except DjangoValidationError as exc:
        raise PaymentReversalError(
            "Payment reversal could not be completed.",
            errors=exc.message_dict if hasattr(exc, "message_dict") else {
                "payment": exc.messages
            },
        ) from exc
    return reversal
