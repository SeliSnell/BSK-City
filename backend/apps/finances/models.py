import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from common.models import SoftDeleteModel, TimeStampedUUIDModel
from apps.organizations.models import Organization
from apps.tenancies.models import Tenancy
from apps.tenants.models import Tenant


class ChargeType(models.TextChoices):
    RENT = "RENT", "Rent"
    DEPOSIT = "DEPOSIT", "Security Deposit"
    SERVICE_CHARGE = "SERVICE_CHARGE", "Service Charge"
    UTILITY = "UTILITY", "Utility"
    LATE_FEE = "LATE_FEE", "Late Fee"
    OTHER = "OTHER", "Other"


class PaymentMethod(models.TextChoices):
    CASH = "CASH", "Cash"
    MOBILE_MONEY = "MOBILE_MONEY", "Mobile Money"
    BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
    OTHER = "OTHER", "Other"


class PaymentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    COMPLETED = "COMPLETED", "Completed"
    FAILED = "FAILED", "Failed"
    REVERSED = "REVERSED", "Reversed"


class Charge(TimeStampedUUIDModel, SoftDeleteModel):
    """A financial obligation billed against a tenancy."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="charges",
    )
    tenancy = models.ForeignKey(
        Tenancy,
        on_delete=models.PROTECT,
        related_name="charges",
    )
    charge_type = models.CharField(
        max_length=20,
        choices=ChargeType.choices,
        db_index=True,
    )
    description = models.CharField(max_length=255, blank=True, default="")
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    currency = models.CharField(max_length=10)
    due_date = models.DateField(db_index=True)
    billing_period_start = models.DateField(blank=True, null=True)
    billing_period_end = models.DateField(blank=True, null=True)
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="created_charges",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["due_date", "created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="charge_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        billing_period_start__isnull=True,
                        billing_period_end__isnull=True,
                    )
                    | Q(
                        billing_period_start__isnull=False,
                        billing_period_end__isnull=False,
                        billing_period_end__gte=models.F("billing_period_start"),
                    )
                ),
                name="charge_billing_period_valid",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(charge_type=ChargeType.RENT)
                    | Q(
                        billing_period_start__isnull=False,
                        billing_period_end__isnull=False,
                    )
                ),
                name="rent_charge_requires_period",
            ),
            models.UniqueConstraint(
                fields=[
                    "organization",
                    "tenancy",
                    "billing_period_start",
                    "billing_period_end",
                ],
                condition=Q(charge_type=ChargeType.RENT, is_deleted=False),
                name="unique_active_rent_charge_period",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "due_date"]),
            models.Index(fields=["tenancy", "charge_type", "due_date"]),
        ]

    def __str__(self):
        return f"{self.get_charge_type_display()} — {self.tenancy.agreement_reference}"

    def clean(self):
        super().clean()
        errors = {}
        self.description = self.description.strip()

        if self.charge_type not in ChargeType.values:
            errors["charge_type"] = "Select a valid charge type."
        if self.amount is not None and self.amount <= 0:
            errors["amount"] = "Charge amount must be greater than zero."
        if self.tenancy_id:
            tenancy = Tenancy.objects.filter(
                pk=self.tenancy_id,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            ).select_related("organization").first()
            if not tenancy:
                errors["tenancy"] = "Charge must reference an active tenancy."
            else:
                self.currency = tenancy.currency.strip().upper()
                if (
                    self.organization_id
                    and tenancy.organization_id != self.organization_id
                ):
                    errors["organization"] = (
                        "Charge and tenancy must belong to the same organization."
                    )
        elif not errors:
            errors["tenancy"] = "A tenancy is required for a charge."

        if (
            self.billing_period_start is None
        ) != (self.billing_period_end is None):
            errors["billing_period_end"] = (
                "Both billing period dates must be provided together."
            )
        elif (
            self.billing_period_start
            and self.billing_period_end
            and self.billing_period_end < self.billing_period_start
        ):
            errors["billing_period_end"] = (
                "Billing period end cannot be before its start."
            )

        if (
            self.charge_type == ChargeType.RENT
            and (self.billing_period_start is None or self.billing_period_end is None)
        ):
            errors["billing_period_start"] = (
                "Rent charges require a billing period."
            )

        if (
            self.charge_type == ChargeType.RENT
            and self.organization_id
            and self.tenancy_id
            and self.billing_period_start
            and self.billing_period_end
        ):
            duplicate_period = Charge.objects.filter(
                organization_id=self.organization_id,
                tenancy_id=self.tenancy_id,
                charge_type=ChargeType.RENT,
                billing_period_start=self.billing_period_start,
                billing_period_end=self.billing_period_end,
            )
            if self.pk:
                duplicate_period = duplicate_period.exclude(pk=self.pk)
            if duplicate_period.exists():
                errors["billing_period_start"] = (
                    "A rent charge already exists for this tenancy and billing period."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.allocations.exists():
            raise ValidationError(
                {"charge": "A charge with payment allocations cannot be deleted."}
            )
        super().delete(*args, **kwargs)


class Payment(TimeStampedUUIDModel):
    """A recorded receipt of money from a tenant for a tenancy."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    tenancy = models.ForeignKey(
        Tenancy,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    payment_reference = models.CharField(max_length=40)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    currency = models.CharField(max_length=10)
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        db_index=True,
    )
    payment_date = models.DateField(db_index=True)
    transaction_reference = models.CharField(max_length=128, blank=True, default="")
    payment_status = models.CharField(
        max_length=16,
        choices=PaymentStatus.choices,
        default=PaymentStatus.COMPLETED,
        db_index=True,
    )
    recorded_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="recorded_payments",
        blank=True,
        null=True,
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-payment_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="payment_amount_positive",
            ),
            models.UniqueConstraint(
                fields=["organization", "payment_reference"],
                name="unique_payment_reference_per_org",
            ),
            models.UniqueConstraint(
                fields=["organization", "payment_method", "transaction_reference"],
                condition=~Q(transaction_reference=""),
                name="unique_external_payment_reference",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "payment_date"]),
            models.Index(fields=["tenancy", "payment_date"]),
            models.Index(fields=["tenant", "payment_date"]),
        ]

    def __str__(self):
        return self.payment_reference

    def clean(self):
        super().clean()
        errors = {}
        self.transaction_reference = self.transaction_reference.strip()
        self.notes = self.notes.strip()

        if self.amount is not None and self.amount <= 0:
            errors["amount"] = "Payment amount must be greater than zero."
        if self.payment_method not in PaymentMethod.values:
            errors["payment_method"] = "Select a valid payment method."
        if self.payment_status not in PaymentStatus.values:
            errors["payment_status"] = "Select a valid payment status."

        tenancy = None
        if self.tenancy_id:
            tenancy = Tenancy.objects.filter(
                pk=self.tenancy_id,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            ).select_related("organization", "tenant").first()
            if not tenancy:
                errors["tenancy"] = "Payment must reference an active tenancy."
            elif self.organization_id and tenancy.organization_id != self.organization_id:
                errors["organization"] = (
                    "Payment and tenancy must belong to the same organization."
                )
        else:
            errors["tenancy"] = "A tenancy is required for a payment."

        if tenancy:
            self.currency = tenancy.currency.strip().upper()
            if self.tenant_id and tenancy.tenant_id != self.tenant_id:
                errors["tenant"] = "Payment tenant must match the tenancy tenant."
            if not self.tenant_id:
                errors["tenant"] = "A tenant is required for a payment."
            if self.transaction_reference:
                duplicate = Payment.objects.filter(
                    organization_id=tenancy.organization_id,
                    payment_method=self.payment_method,
                    transaction_reference__iexact=self.transaction_reference,
                )
                if self.pk:
                    duplicate = duplicate.exclude(pk=self.pk)
                if duplicate.exists():
                    errors["transaction_reference"] = (
                        "This transaction reference has already been recorded."
                    )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if not self.payment_reference:
            self.payment_reference = f"PAY-{uuid.uuid4().hex.upper()}"
        if self.payment_status == PaymentStatus.REVERSED:
            reversal_exists = PaymentReversal.objects.filter(
                payment_id=self.pk
            ).exists()
            if not reversal_exists:
                raise ValidationError(
                    {
                        "payment_status": (
                            "Use the payment reversal workflow to reverse a payment."
                        )
                    }
                )
        if self.pk:
            current_status = Payment.objects.filter(pk=self.pk).values_list(
                "payment_status",
                flat=True,
            ).first()
            if (
                current_status == PaymentStatus.REVERSED
                and self.payment_status != PaymentStatus.REVERSED
            ):
                raise ValidationError(
                    {"payment_status": "A reversed payment cannot be reinstated."}
                )
        self.clean()
        super().save(*args, **kwargs)


class PaymentReversal(TimeStampedUUIDModel):
    """Immutable audit record for a payment reversal."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="payment_reversals",
    )
    payment = models.OneToOneField(
        Payment,
        on_delete=models.PROTECT,
        related_name="reversal",
    )
    reason = models.TextField()
    reversed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="payment_reversals",
    )
    reversed_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-reversed_at"]

    def clean(self):
        super().clean()
        errors = {}
        self.reason = (self.reason or "").strip()
        if not self.reason:
            errors["reason"] = "A reason is required to reverse a payment."
        if self.payment_id:
            payment = Payment.objects.filter(pk=self.payment_id).first()
            if not payment:
                errors["payment"] = "Select an existing payment."
            else:
                if self.organization_id and payment.organization_id != self.organization_id:
                    errors["organization"] = (
                        "Payment and reversal must belong to the same organization."
                    )
                if payment.payment_status != PaymentStatus.COMPLETED:
                    errors["payment"] = "Only completed payments can be reversed."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.pk and PaymentReversal.objects.filter(pk=self.pk).exists():
            raise ValidationError("Payment reversal audit records are immutable.")
        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Payment reversal audit records cannot be deleted.")


class PaymentReceipt(TimeStampedUUIDModel):
    """Immutable receipt metadata and transaction snapshot for a payment."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="payment_receipts",
    )
    payment = models.OneToOneField(
        Payment,
        on_delete=models.PROTECT,
        related_name="receipt",
    )
    receipt_number = models.CharField(max_length=48)
    receipt_data = models.JSONField(default=dict, editable=False)
    issued_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="issued_payment_receipts",
    )
    issued_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-issued_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "receipt_number"],
                name="unique_receipt_number_per_org",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        self.receipt_number = self.receipt_number.strip().upper()
        if not self.receipt_number:
            errors["receipt_number"] = "A receipt number is required."
        if self.payment_id:
            payment = Payment.objects.filter(pk=self.payment_id).first()
            if not payment:
                errors["payment"] = "Select an existing payment."
            else:
                if self.organization_id and payment.organization_id != self.organization_id:
                    errors["organization"] = (
                        "Payment and receipt must belong to the same organization."
                    )
                if payment.payment_status != PaymentStatus.COMPLETED:
                    errors["payment"] = (
                        "Receipts can only be issued for completed payments."
                    )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.pk and PaymentReceipt.objects.filter(pk=self.pk).exists():
            raise ValidationError("Payment receipts are immutable.")
        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Payment receipts cannot be deleted.")


class PaymentAllocation(TimeStampedUUIDModel):
    """Records the portion of a completed payment applied to a charge."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="payment_allocations",
    )
    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name="allocations",
    )
    charge = models.ForeignKey(
        Charge,
        on_delete=models.PROTECT,
        related_name="allocations",
    )
    allocated_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="created_payment_allocations",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(allocated_amount__gt=0),
                name="allocation_amount_positive",
            ),
            models.UniqueConstraint(
                fields=["payment", "charge"],
                name="unique_payment_charge_allocation",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "created_at"]),
            models.Index(fields=["charge", "created_at"]),
        ]

    def __str__(self):
        return f"{self.payment.payment_reference} → {self.charge_id}"

    def clean(self):
        super().clean()
        errors = {}
        if self.allocated_amount is not None and self.allocated_amount <= 0:
            errors["allocated_amount"] = (
                "Allocated amount must be greater than zero."
            )

        payment = None
        if self.payment_id:
            payment = Payment.objects.filter(pk=self.payment_id).first()
            if not payment:
                errors["payment"] = "Allocation must reference an existing payment."
            elif payment.payment_status != PaymentStatus.COMPLETED:
                errors["payment"] = "Only completed payments can be allocated."
            elif self.organization_id and payment.organization_id != self.organization_id:
                errors["organization"] = (
                    "Allocation and payment must belong to the same organization."
                )
        else:
            errors["payment"] = "A payment is required for an allocation."

        charge = None
        if self.charge_id:
            charge = Charge.objects.filter(pk=self.charge_id).first()
            if not charge:
                errors["charge"] = "Allocation must reference an active charge."
            elif self.organization_id and charge.organization_id != self.organization_id:
                errors["organization"] = (
                    "Allocation and charge must belong to the same organization."
                )
        else:
            errors["charge"] = "A charge is required for an allocation."

        if payment and charge:
            if payment.organization_id != charge.organization_id:
                errors["charge"] = (
                    "Payment and charge must belong to the same organization."
                )
            if payment.tenancy_id != charge.tenancy_id:
                errors["charge"] = "Payment and charge must belong to the same tenancy."

            duplicate = PaymentAllocation.objects.filter(
                payment_id=payment.id,
                charge_id=charge.id,
            )
            if self.pk:
                duplicate = duplicate.exclude(pk=self.pk)
            if duplicate.exists():
                errors["charge"] = (
                    "This payment already has an allocation for the selected charge."
                )

            payment_allocated = PaymentAllocation.objects.filter(
                payment_id=payment.id,
                payment__payment_status=PaymentStatus.COMPLETED,
            ).aggregate(total=models.Sum("allocated_amount"))["total"] or Decimal("0")
            charge_allocated = PaymentAllocation.objects.filter(
                charge_id=charge.id,
                payment__payment_status=PaymentStatus.COMPLETED,
            ).aggregate(total=models.Sum("allocated_amount"))["total"] or Decimal("0")
            if (
                self.allocated_amount is not None
                and self.allocated_amount > payment.amount - payment_allocated
            ):
                errors["allocated_amount"] = (
                    "Allocation exceeds the payment's remaining amount."
                )
            if (
                self.allocated_amount is not None
                and self.allocated_amount > charge.amount - charge_allocated
            ):
                errors["allocated_amount"] = (
                    "Allocation exceeds the charge's outstanding balance."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
