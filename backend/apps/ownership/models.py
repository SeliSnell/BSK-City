from decimal import Decimal
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from common.models import SoftDeleteModel, TimeStampedUUIDModel
from apps.organizations.models import Organization
from apps.properties.models import Property, PropertyUnit


class PropertyOwnerType(models.TextChoices):
    INDIVIDUAL = "INDIVIDUAL", "Individual"
    COMPANY = "COMPANY", "Company"


class PropertyOwner(TimeStampedUUIDModel, SoftDeleteModel):
    """An individual or company that owns properties managed by an organization."""

    managing_organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="managed_property_owners",
    )
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="property_owner_profiles",
        blank=True,
        null=True,
        help_text="Optional platform organization representing a company owner.",
    )
    owner_type = models.CharField(
        max_length=16,
        choices=PropertyOwnerType.choices,
        default=PropertyOwnerType.INDIVIDUAL,
        db_index=True,
    )
    full_name_or_company_name = models.CharField(max_length=255)
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=32, blank=True, default="")
    address = models.TextField(blank=True, default="")
    identification_reference = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Sensitive identity reference. Visible only to organization admins and property managers.",
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["full_name_or_company_name"]
        indexes = [
            models.Index(fields=["managing_organization", "owner_type"]),
            models.Index(fields=["managing_organization", "full_name_or_company_name"]),
        ]

    def __str__(self):
        return self.full_name_or_company_name

    def clean(self):
        super().clean()
        self.full_name_or_company_name = self.full_name_or_company_name.strip()
        self.email = self.email.strip().lower()
        self.phone = self.phone.strip()
        self.address = self.address.strip()
        self.identification_reference = self.identification_reference.strip()
        self.notes = self.notes.strip()

        if not self.full_name_or_company_name:
            raise ValidationError({
                "full_name_or_company_name": "Name cannot be blank."
            })
        if self.managing_organization_id and not Organization.objects.filter(
            pk=self.managing_organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            raise ValidationError({
                "managing_organization": "Owner records require an active managing organization."
            })
        if self.organization_id and not Organization.objects.filter(
            pk=self.organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            raise ValidationError({
                "organization": "The represented organization must be active."
            })

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class PropertyOwnership(TimeStampedUUIDModel, SoftDeleteModel):
    """Records an owner's share of a property or an individual property unit."""

    property = models.ForeignKey(
        Property,
        on_delete=models.PROTECT,
        related_name="ownerships",
    )
    property_unit = models.ForeignKey(
        PropertyUnit,
        on_delete=models.PROTECT,
        related_name="ownerships",
        blank=True,
        null=True,
    )
    owner = models.ForeignKey(
        PropertyOwner,
        on_delete=models.PROTECT,
        related_name="ownerships",
    )
    ownership_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
    )
    ownership_start_date = models.DateField()
    ownership_end_date = models.DateField(blank=True, null=True)
    is_primary_owner = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary_owner", "owner__full_name_or_company_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["property", "owner"],
                condition=Q(is_deleted=False, property_unit__isnull=True),
                name="unique_active_property_owner",
            ),
            models.UniqueConstraint(
                fields=["property", "property_unit", "owner"],
                condition=Q(is_deleted=False, property_unit__isnull=False),
                name="unique_active_unit_owner",
            ),
            models.CheckConstraint(
                condition=(
                    Q(ownership_percentage__isnull=True)
                    | Q(ownership_percentage__gte=0, ownership_percentage__lte=100)
                ),
                name="ownership_percentage_in_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(ownership_end_date__isnull=True)
                    | Q(ownership_end_date__gte=models.F("ownership_start_date"))
                ),
                name="ownership_dates_in_order",
            ),
        ]
        indexes = [
            models.Index(fields=["property", "is_primary_owner"]),
            models.Index(fields=["owner", "ownership_start_date"]),
        ]

    def __str__(self):
        target = self.property_unit or self.property
        return f"{self.owner} → {target}"

    def clean(self):
        super().clean()
        errors = {}
        property_record = None
        if self.property_id:
            property_record = Property.objects.filter(
                pk=self.property_id,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            ).select_related("organization").first()
            if not property_record:
                errors["property"] = "Ownership must reference an active property."

        if self.property_unit_id:
            unit = PropertyUnit.objects.filter(
                pk=self.property_unit_id,
                is_deleted=False,
                property__is_deleted=False,
            ).select_related("property").first()
            if not unit:
                errors["property_unit"] = "Ownership must reference an active property unit."
            elif self.property_id and unit.property_id != self.property_id:
                errors["property_unit"] = "The unit must belong to the selected property."

        owner = None
        if self.owner_id:
            owner = PropertyOwner.objects.filter(
                pk=self.owner_id,
                managing_organization__is_active=True,
                managing_organization__is_deleted=False,
            ).first()
            if not owner:
                errors["owner"] = "Ownership must reference an active owner profile."

        if property_record and owner and (
            owner.managing_organization_id != property_record.organization_id
        ):
            errors["owner"] = "The owner profile must belong to the property's organization."

        if self.ownership_percentage is not None and not (
            Decimal("0") <= self.ownership_percentage <= Decimal("100")
        ):
            errors["ownership_percentage"] = "Ownership percentage must be between 0 and 100."

        if (
            self.ownership_start_date
            and self.ownership_end_date
            and self.ownership_end_date < self.ownership_start_date
        ):
            errors["ownership_end_date"] = "End date cannot be before start date."

        if not errors:
            duplicate_owner = PropertyOwnership.objects.filter(
                property_id=self.property_id,
                property_unit_id=self.property_unit_id,
                owner_id=self.owner_id,
                is_deleted=False,
            )
            if self.pk:
                duplicate_owner = duplicate_owner.exclude(pk=self.pk)
            if duplicate_owner.exists():
                errors["owner"] = (
                    "This owner already has an active ownership record for this target."
                )

        if not errors and self.ownership_percentage is not None:
            overlapping = PropertyOwnership.objects.filter(
                property_id=self.property_id,
                property_unit_id=self.property_unit_id,
                is_deleted=False,
                ownership_percentage__isnull=False,
            ).filter(
                Q(ownership_end_date__isnull=True)
                | Q(ownership_end_date__gte=self.ownership_start_date)
            )
            if self.ownership_end_date:
                overlapping = overlapping.filter(
                    ownership_start_date__lte=self.ownership_end_date
                )
            if self.pk:
                overlapping = overlapping.exclude(pk=self.pk)
            ownership_periods = list(overlapping.values_list(
                "ownership_start_date",
                "ownership_end_date",
                "ownership_percentage",
            ))
            check_dates = {self.ownership_start_date}
            check_dates.update(
                period_start
                for period_start, _, _ in ownership_periods
                if period_start >= self.ownership_start_date
                and (
                    self.ownership_end_date is None
                    or period_start <= self.ownership_end_date
                )
            )
            for check_date in check_dates:
                current_total = sum(
                    (
                        share
                        for period_start, period_end, share in ownership_periods
                        if period_start <= check_date
                        and (period_end is None or period_end >= check_date)
                    ),
                    Decimal("0"),
                )
                if current_total + self.ownership_percentage > Decimal("100"):
                    errors["ownership_percentage"] = (
                        "Combined ownership percentages cannot exceed 100 for overlapping ownership periods."
                    )
                    break

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class PropertyManagementFeeType(models.TextChoices):
    PERCENTAGE = "PERCENTAGE", "Percentage"
    FIXED_AMOUNT = "FIXED_AMOUNT", "Fixed Amount"


class PropertyManagementStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"
    TERMINATED = "TERMINATED", "Terminated"


class PropertyManagementAssignment(TimeStampedUUIDModel, SoftDeleteModel):
    """Records an organization's management of a property or an individual unit."""

    property = models.ForeignKey(
        Property,
        on_delete=models.PROTECT,
        related_name="management_assignments",
    )
    property_unit = models.ForeignKey(
        PropertyUnit,
        on_delete=models.PROTECT,
        related_name="management_assignments",
        blank=True,
        null=True,
    )
    managing_organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="property_management_assignments",
    )
    management_start_date = models.DateField()
    management_end_date = models.DateField(blank=True, null=True)
    management_fee_type = models.CharField(
        max_length=16,
        choices=PropertyManagementFeeType.choices,
        default=PropertyManagementFeeType.PERCENTAGE,
    )
    management_fee_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    status = models.CharField(
        max_length=16,
        choices=PropertyManagementStatus.choices,
        default=PropertyManagementStatus.ACTIVE,
        db_index=True,
    )

    class Meta:
        ordering = ["-management_start_date", "property__property_name"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(management_end_date__isnull=True)
                    | Q(management_end_date__gte=models.F("management_start_date"))
                ),
                name="management_assignment_dates_in_order",
            ),
            models.CheckConstraint(
                condition=(
                    Q(management_fee_value__gte=0)
                    & (
                        ~Q(management_fee_type=PropertyManagementFeeType.PERCENTAGE)
                        | Q(management_fee_value__lte=100)
                    )
                ),
                name="management_assignment_fee_in_range",
            ),
        ]
        indexes = [
            models.Index(fields=["managing_organization", "status"]),
            models.Index(fields=["property", "management_start_date"]),
        ]

    def __str__(self):
        target = self.property_unit or self.property
        return f"{self.managing_organization} manages {target}"

    def clean(self):
        super().clean()
        errors = {}
        property_record = None
        if self.property_id:
            property_record = Property.objects.filter(
                pk=self.property_id,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            ).first()
            if not property_record:
                errors["property"] = "Management assignment must reference an active property."

        if self.property_unit_id:
            unit = PropertyUnit.objects.filter(
                pk=self.property_unit_id,
                is_deleted=False,
                property__is_deleted=False,
                property__organization__is_active=True,
                property__organization__is_deleted=False,
            ).first()
            if not unit:
                errors["property_unit"] = (
                    "Management assignment must reference an active property unit."
                )
            elif self.property_id and unit.property_id != self.property_id:
                errors["property_unit"] = "The unit must belong to the selected property."

        if self.managing_organization_id and not Organization.objects.filter(
            pk=self.managing_organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            errors["managing_organization"] = (
                "Management assignments require an active managing organization."
            )

        if (
            self.management_start_date
            and self.management_end_date
            and self.management_end_date < self.management_start_date
        ):
            errors["management_end_date"] = "End date cannot be before start date."

        if self.management_fee_type not in PropertyManagementFeeType.values:
            errors["management_fee_type"] = "Select a valid management fee type."
        if self.status not in PropertyManagementStatus.values:
            errors["status"] = "Select a valid management assignment status."
        if self.management_fee_value is not None and self.management_fee_value < 0:
            errors["management_fee_value"] = "Management fee cannot be negative."
        if (
            self.management_fee_type == PropertyManagementFeeType.PERCENTAGE
            and self.management_fee_value is not None
            and self.management_fee_value > 100
        ):
            errors["management_fee_value"] = (
                "Percentage management fees cannot exceed 100."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
