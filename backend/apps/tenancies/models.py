import os
import uuid
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from common.models import SoftDeleteModel, TimeStampedUUIDModel
from apps.organizations.models import Organization
from apps.properties.models import Property, PropertyUnit
from apps.properties.storage import PrivateStorage
from apps.tenants.models import Tenant


def tenancy_document_upload_path(instance, filename):
    extension = os.path.splitext(filename.replace("\\", "/"))[1].lower()
    return (
        f"{instance.organization_id}/tenancies/{instance.pk}/"
        f"{uuid.uuid4().hex}{extension}"
    )


class TenancyType(models.TextChoices):
    RESIDENTIAL = "RESIDENTIAL", "Residential"
    COMMERCIAL = "COMMERCIAL", "Commercial"
    OTHER = "OTHER", "Other"


class PaymentFrequency(models.TextChoices):
    DAILY = "DAILY", "Daily"
    WEEKLY = "WEEKLY", "Weekly"
    MONTHLY = "MONTHLY", "Monthly"
    QUARTERLY = "QUARTERLY", "Quarterly"
    HALF_YEARLY = "HALF_YEARLY", "Half-yearly"
    YEARLY = "YEARLY", "Yearly"
    CUSTOM = "CUSTOM", "Custom"


class TenancyStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    PENDING_APPROVAL = "PENDING_APPROVAL", "Pending Approval"
    PENDING_ACTIVATION = "PENDING_ACTIVATION", "Pending Activation"
    ACTIVE = "ACTIVE", "Active"
    EXPIRED = "EXPIRED", "Expired"
    TERMINATED = "TERMINATED", "Terminated"
    CANCELLED = "CANCELLED", "Cancelled"


class Tenancy(TimeStampedUUIDModel, SoftDeleteModel):
    """Lease foundation used to associate tenants and authorized occupants."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="tenancies",
    )
    property = models.ForeignKey(
        Property,
        on_delete=models.PROTECT,
        related_name="tenancies",
    )
    property_unit = models.ForeignKey(
        PropertyUnit,
        on_delete=models.PROTECT,
        related_name="tenancies",
        blank=True,
        null=True,
    )
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name="tenancies",
    )
    agreement_reference = models.CharField(max_length=64)
    tenancy_type = models.CharField(
        max_length=16,
        choices=TenancyType.choices,
        default=TenancyType.RESIDENTIAL,
    )
    start_date = models.DateField()
    end_date = models.DateField(blank=True, null=True)
    rent_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    currency = models.CharField(max_length=10, default="GHS")
    payment_frequency = models.CharField(
        max_length=16,
        choices=PaymentFrequency.choices,
        default=PaymentFrequency.MONTHLY,
    )
    payment_due_day = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(31)],
    )
    security_deposit = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    status = models.CharField(
        max_length=24,
        choices=TenancyStatus.choices,
        default=TenancyStatus.DRAFT,
        db_index=True,
    )
    allow_shared_occupancy = models.BooleanField(
        default=False,
        db_index=True,
        help_text=(
            "When true, this tenancy may share its occupancy space with other "
            "tenancies that are also marked for shared occupancy. Overlap is "
            "permitted only when BOTH tenancies opt in."
        ),
    )
    agreement_document = models.FileField(
        upload_to=tenancy_document_upload_path,
        storage=PrivateStorage(),
        blank=True,
        null=True,
    )
    notes = models.TextField(blank=True, default="")
    termination_date = models.DateField(
        blank=True,
        null=True,
        help_text="Effective end date recorded when a tenancy is terminated or cancelled.",
    )
    termination_reason = models.TextField(
        blank=True,
        default="",
        help_text="Reason recorded when a tenancy is terminated or cancelled.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_tenancies",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-start_date", "agreement_reference"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "agreement_reference"],
                condition=models.Q(is_deleted=False),
                name="unique_active_agreement_reference_per_org",
            ),
            models.CheckConstraint(
                condition=~models.Q(agreement_reference=""),
                name="tenancy_agreement_reference_not_blank",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(end_date__isnull=True)
                    | models.Q(end_date__gte=models.F("start_date"))
                ),
                name="tenancy_dates_in_order",
            ),
            models.CheckConstraint(
                condition=models.Q(rent_amount__gte=0),
                name="tenancy_rent_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(security_deposit__gte=0),
                name="tenancy_deposit_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(payment_due_day__gte=1, payment_due_day__lte=31),
                name="tenancy_due_day_in_range",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["property", "property_unit", "status"]),
            models.Index(fields=["tenant", "start_date"]),
        ]

    def __str__(self):
        return self.agreement_reference

    def clean(self):
        super().clean()
        self.agreement_reference = self.agreement_reference.strip().upper()
        self.currency = self.currency.strip().upper()
        self.notes = self.notes.strip()
        self.termination_reason = self.termination_reason.strip()
        errors = {}
        if not self.agreement_reference:
            errors["agreement_reference"] = "Agreement reference cannot be blank."
        elif self.organization_id:
            duplicate = Tenancy.objects.filter(
                organization_id=self.organization_id,
                agreement_reference__iexact=self.agreement_reference,
            )
            if self.pk:
                duplicate = duplicate.exclude(pk=self.pk)
            if duplicate.exists():
                errors["agreement_reference"] = (
                    "An agreement with this reference already exists in this organization."
                )
        if self.organization_id and not Organization.objects.filter(
            pk=self.organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            errors["organization"] = "Tenancies require an active organization."
        if self.property_id:
            property_record = Property.objects.filter(
                pk=self.property_id,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            ).first()
            if not property_record:
                errors["property"] = "Tenancy must reference an active property."
            elif self.organization_id and property_record.organization_id != self.organization_id:
                errors["property"] = "Property must belong to the tenancy organization."
        if self.tenant_id:
            tenant = Tenant.objects.filter(
                pk=self.tenant_id,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            ).first()
            if not tenant:
                errors["tenant"] = "Tenancy must reference an active tenant profile."
            elif self.organization_id and tenant.organization_id != self.organization_id:
                errors["tenant"] = "Tenant must belong to the tenancy organization."
        if self.property_unit_id:
            unit = PropertyUnit.objects.filter(
                pk=self.property_unit_id,
                is_deleted=False,
                property__is_deleted=False,
            ).first()
            if not unit:
                errors["property_unit"] = "Tenancy must reference an active property unit."
            elif self.property_id and unit.property_id != self.property_id:
                errors["property_unit"] = "Unit must belong to the selected property."
        if self.end_date and self.start_date and self.end_date < self.start_date:
            errors["end_date"] = "End date cannot be before start date."
        if self.rent_amount is not None and self.rent_amount < 0:
            errors["rent_amount"] = "Rent amount cannot be negative."
        if self.security_deposit is not None and self.security_deposit < 0:
            errors["security_deposit"] = "Security deposit cannot be negative."
        if (
            self.termination_date
            and self.start_date
            and self.termination_date < self.start_date
        ):
            errors["termination_date"] = "Termination date cannot be before the start date."
        if not 1 <= self.payment_due_day <= 31:
            errors["payment_due_day"] = "Payment due day must be between 1 and 31."
        if self.tenancy_type not in TenancyType.values:
            errors["tenancy_type"] = "Select a valid tenancy type."
        if self.payment_frequency not in PaymentFrequency.values:
            errors["payment_frequency"] = "Select a valid payment frequency."
        if self.status not in TenancyStatus.values:
            errors["status"] = "Select a valid tenancy status."
        if self.currency and len(self.currency) > 10:
            errors["currency"] = "Currency code cannot exceed 10 characters."
        # Overlap validation (P1-LEASE-03). Only an ACTIVE tenancy occupies the
        # space, so two active tenancies may not cover the same space during
        # overlapping periods (unless both opt into shared occupancy).
        if self.status == TenancyStatus.ACTIVE:
            conflicts = find_overlapping_tenancies(self)
            if conflicts.exists():
                errors["non_field_errors"] = (
                    "This tenancy's occupancy period overlaps an existing "
                    f"active {describe_overlap_conflict(conflicts.first())}. "
                    "Two active tenancies cannot occupy the same space during "
                    "overlapping periods unless both are marked for shared "
                    "occupancy."
                )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class TenancyEventType(models.TextChoices):
    CREATED = "CREATED", "Created"
    SUBMITTED_FOR_APPROVAL = "SUBMITTED_FOR_APPROVAL", "Submitted for approval"
    APPROVED = "APPROVED", "Approved"
    ACTIVATED = "ACTIVATED", "Activated"
    TERMS_UPDATED = "TERMS_UPDATED", "Terms updated"
    RENEWED = "RENEWED", "Renewed"
    NOTICE_ISSUED = "NOTICE_ISSUED", "Notice issued"
    TERMINATED = "TERMINATED", "Terminated"
    CANCELLED = "CANCELLED", "Cancelled"
    EXPIRED = "EXPIRED", "Expired"


class TenancyEvent(TimeStampedUUIDModel):
    """Immutable, append-only audit log for a tenancy.

    Records every lifecycle transition (created, submitted, approved,
    activated, terminated, cancelled, expired) and every modification of an
    important lease term (rent, dates, frequency, deposit, parties). Term
    changes capture the before/after values so historical agreements are never
    silently overwritten. Events are created by the lifecycle service and the
    view layer within the same transaction as the change they document.
    """

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="tenancy_events",
    )
    tenancy = models.ForeignKey(
        Tenancy,
        on_delete=models.CASCADE,
        related_name="events",
    )
    event_type = models.CharField(
        max_length=32,
        choices=TenancyEventType.choices,
        db_index=True,
    )
    from_status = models.CharField(
        max_length=24,
        choices=TenancyStatus.choices,
        blank=True,
        null=True,
    )
    to_status = models.CharField(
        max_length=24,
        choices=TenancyStatus.choices,
        blank=True,
        null=True,
    )
    description = models.TextField(blank=True, default="")
    changes = models.JSONField(default=dict, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="tenancy_events",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenancy", "-created_at"]),
            models.Index(fields=["organization", "event_type"]),
        ]

    def __str__(self):
        return f"{self.tenancy.agreement_reference} · {self.get_event_type_display()}"


class TenancyDocumentType(models.TextChoices):
    SIGNED_AGREEMENT = "SIGNED_AGREEMENT", "Signed agreement"
    ID_DOCUMENT = "ID_DOCUMENT", "Identity document"
    INSPECTION_REPORT = "INSPECTION_REPORT", "Inspection report"
    HANDOVER_DOCUMENT = "HANDOVER_DOCUMENT", "Handover document"
    OTHER = "OTHER", "Other"


def tenancy_document_file_path(instance, filename):
    extension = os.path.splitext(filename.replace("\\", "/"))[1].lower()
    return (
        f"{instance.organization_id}/tenancies/{instance.tenancy_id}/"
        f"{uuid.uuid4().hex}{extension}"
    )


class TenancyDocument(TimeStampedUUIDModel, SoftDeleteModel):
    """A private document attached to a tenancy (P1-LEASE-05).

    Holds signed agreements, identity documents, inspection reports, handover
    records and other authorized documents. Files live in private storage with
    no public URLs; downloads stream through an authenticated, organization-
    scoped endpoint.
    """

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="tenancy_documents",
    )
    tenancy = models.ForeignKey(
        Tenancy,
        on_delete=models.PROTECT,
        related_name="documents",
    )
    document_type = models.CharField(
        max_length=32,
        choices=TenancyDocumentType.choices,
        db_index=True,
    )
    file = models.FileField(
        storage=PrivateStorage(),
        upload_to=tenancy_document_file_path,
    )
    original_filename = models.CharField(max_length=255)
    description = models.CharField(max_length=500, blank=True, default="")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="tenancy_documents",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenancy", "document_type"]),
            models.Index(fields=["organization", "document_type"]),
        ]

    def __str__(self):
        return f"{self.get_document_type_display()}: {self.original_filename}"

    def clean(self):
        super().clean()
        if self.tenancy_id and not Tenancy.objects.filter(
            pk=self.tenancy_id,
            is_deleted=False,
            organization__is_active=True,
            organization__is_deleted=False,
        ).exists():
            raise ValidationError({"tenancy": "Document must belong to an active tenancy."})
        if (
            self.organization_id
            and self.tenancy_id
            and Tenancy.objects.filter(pk=self.tenancy_id).values_list(
                "organization_id", flat=True
            ).first() != self.organization_id
        ):
            raise ValidationError(
                {"organization": "Organization must match the tenancy's organization."}
            )
        if not self.original_filename.strip():
            raise ValidationError({"original_filename": "A filename is required."})
        self.original_filename = self.original_filename.strip()
        self.description = self.description.strip()

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# Overlap validation (P1-LEASE-03)
# ---------------------------------------------------------------------------
# Only an ACTIVE tenancy represents an actual occupancy. Drafts, pending
# approvals and pending activations are applications that have not taken the
# space yet, and terminal states have released it, so they do not block a
# competing application. Overlap is therefore enforced only between ACTIVE
# tenancies — exactly "no two active tenancies on the same unit in the same
# period".
OCCUPYING_STATUSES = (TenancyStatus.ACTIVE,)


def find_overlapping_tenancies(tenancy):
    """Return tenancies whose occupancy conflicts with ``tenancy``.

    A conflict exists when another non-deleted, ACTIVE tenancy targets the
    same occupancy space and its date range overlaps the candidate's range.
    The occupancy space is:

      * the same ``property_unit`` for unit tenancies, **or**
      * any whole-property tenancy (``property_unit`` is null) on the same
        property — a whole-property tenancy occupies every unit in that
        property, so it conflicts with both unit and whole-property tenancies.

    Date ranges use inclusive bounds; a null ``end_date`` means open-ended
    (overlaps everything that starts on or after the candidate's start).

    Two tenancies may coexist despite an overlap only when *both* have
    ``allow_shared_occupancy=True``.
    """
    if not tenancy.organization_id or not tenancy.property_id or not tenancy.start_date:
        return Tenancy.objects.none()

    conflicts = Tenancy.objects.filter(
        organization_id=tenancy.organization_id,
        property_id=tenancy.property_id,
        is_deleted=False,
        status__in=OCCUPYING_STATUSES,
    ).select_related("property", "property_unit")
    if tenancy.pk:
        conflicts = conflicts.exclude(pk=tenancy.pk)

    # Occupancy target overlap.
    if tenancy.property_unit_id:
        # A unit tenancy conflicts with the same unit, or with a whole-property
        # tenancy (unit is null) on the same property.
        conflicts = conflicts.filter(
            Q(property_unit_id=tenancy.property_unit_id)
            | Q(property_unit__isnull=True)
        )
    # A whole-property tenancy conflicts with every tenancy on the property.

    # Date range overlap: E.start <= C.end AND C.start <= E.end, with a null
    # end treated as open-ended (no upper bound).
    conflicts = conflicts.filter(
        Q(end_date__gte=tenancy.start_date) | Q(end_date__isnull=True)
    )
    if tenancy.end_date is not None:
        conflicts = conflicts.filter(start_date__lte=tenancy.end_date)

    # Shared occupancy is a mutual arrangement: both sides must opt in. When the
    # candidate opts in, tenancies that also opt in are not conflicts.
    if tenancy.allow_shared_occupancy:
        conflicts = conflicts.exclude(allow_shared_occupancy=True)

    return conflicts


def describe_overlap_conflict(conflict):
    """Build a human-readable description of an overlapping tenancy."""
    if conflict.property_unit_id:
        space = f"unit {conflict.property_unit.unit_reference}"
    else:
        space = "the property (whole-property tenancy)"
    return (
        f"tenancy {conflict.agreement_reference} "
        f"({conflict.get_status_display().lower()}, {space})"
    )
