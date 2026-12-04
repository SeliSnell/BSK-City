import os
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.organizations.models import Organization
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.properties.models import Property, PropertyUnit
from apps.properties.storage import PrivateStorage
from apps.tenancies.models import Tenancy
from common.models import SoftDeleteModel, TimeStampedUUIDModel


INSPECTOR_ROLES = {
    MembershipRole.ORG_ADMIN,
    MembershipRole.PROPERTY_MANAGER,
    MembershipRole.ESTATE_OFFICER,
}


def inspection_checklist_photo_upload_path(instance, filename):
    extension = os.path.splitext(filename.replace("\\", "/"))[1].lower()
    return (
        f"{instance.organization_id}/inspections/{instance.inspection_id}/"
        f"checklist/{instance.checklist_item_id}/{uuid.uuid4().hex}{extension}"
    )


class InspectionType(models.TextChoices):
    MOVE_IN = "MOVE_IN", "Move-in"
    ROUTINE = "ROUTINE", "Routine"
    MOVE_OUT = "MOVE_OUT", "Move-out"
    MAINTENANCE = "MAINTENANCE", "Maintenance"
    OTHER = "OTHER", "Other"


class InspectionStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED", "Scheduled"
    IN_PROGRESS = "IN_PROGRESS", "In progress"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"


class InspectionCondition(models.TextChoices):
    NOT_INSPECTED = "NOT_INSPECTED", "Not inspected"
    EXCELLENT = "EXCELLENT", "Excellent"
    GOOD = "GOOD", "Good"
    FAIR = "FAIR", "Fair"
    POOR = "POOR", "Poor"
    NOT_APPLICABLE = "NOT_APPLICABLE", "Not applicable"


class Inspection(TimeStampedUUIDModel, SoftDeleteModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="inspections",
    )
    property = models.ForeignKey(
        Property,
        on_delete=models.PROTECT,
        related_name="inspections",
    )
    property_unit = models.ForeignKey(
        PropertyUnit,
        on_delete=models.PROTECT,
        related_name="inspections",
        blank=True,
        null=True,
    )
    tenancy = models.ForeignKey(
        Tenancy,
        on_delete=models.PROTECT,
        related_name="inspections",
        blank=True,
        null=True,
    )
    inspection_type = models.CharField(
        max_length=16,
        choices=InspectionType.choices,
        db_index=True,
    )
    inspection_date = models.DateField(default=timezone.localdate, db_index=True)
    inspector = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="property_inspections",
    )
    status = models.CharField(
        max_length=16,
        choices=InspectionStatus.choices,
        default=InspectionStatus.SCHEDULED,
        db_index=True,
    )
    summary = models.TextField(blank=True, default="")
    notes = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_property_inspections",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-inspection_date", "-created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "inspection_date"]),
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["property", "inspection_date"]),
        ]

    def __str__(self):
        return f"{self.get_inspection_type_display()} - {self.property}"

    def clean(self):
        super().clean()
        self.summary = self.summary.strip()
        self.notes = self.notes.strip()
        errors = {}

        if self.inspection_type not in InspectionType.values:
            errors["inspection_type"] = "Select a valid inspection type."
        if self.status not in InspectionStatus.values:
            errors["status"] = "Select a valid inspection status."
        if self.organization_id and not Organization.objects.filter(
            pk=self.organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            errors["organization"] = "Inspections require an active organization."

        if self.property_id:
            property_record_exists = Property.objects.filter(
                pk=self.property_id,
                organization_id=self.organization_id,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            ).exists()
            if not property_record_exists:
                errors["property"] = "Property must belong to this organization."

        if self.property_unit_id:
            unit = PropertyUnit.objects.filter(
                pk=self.property_unit_id,
                property__organization_id=self.organization_id,
                property__is_deleted=False,
                is_deleted=False,
            ).first()
            if not unit:
                errors["property_unit"] = "Unit must belong to this organization."
            elif self.property_id and unit.property_id != self.property_id:
                errors["property_unit"] = "Unit must belong to the selected property."

        if self.tenancy_id:
            tenancy = Tenancy.objects.filter(
                pk=self.tenancy_id,
                organization_id=self.organization_id,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            ).first()
            if not tenancy:
                errors["tenancy"] = "Tenancy must belong to this organization."
            else:
                if self.property_id and tenancy.property_id != self.property_id:
                    errors["tenancy"] = "Tenancy must belong to the selected property."
                if (
                    self.property_unit_id
                    and tenancy.property_unit_id
                    and tenancy.property_unit_id != self.property_unit_id
                ):
                    errors["tenancy"] = "Tenancy must match the selected property unit."

        if self.inspector_id:
            inspector = type(self).get_inspector_queryset(
                self.organization_id
            ).filter(pk=self.inspector_id).exists()
            if not inspector and not self.inspector.is_superuser:
                existing_inspector_id = None
                if self.pk:
                    existing_inspector_id = (
                        Inspection.all_objects.filter(pk=self.pk)
                        .values_list("inspector_id", flat=True)
                        .first()
                    )
                if self._state.adding or existing_inspector_id != self.inspector_id:
                    errors["inspector"] = (
                        "Inspector must have an active operations membership "
                        "in this organization."
                    )

        if errors:
            raise ValidationError(errors)

    @staticmethod
    def get_inspector_queryset(organization_id):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        return User.objects.filter(
            is_active=True,
            memberships__organization_id=organization_id,
            memberships__role__in=INSPECTOR_ROLES,
            memberships__status=MembershipStatus.ACTIVE,
            memberships__is_deleted=False,
            memberships__organization__is_active=True,
            memberships__organization__is_deleted=False,
        ).distinct()

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class InspectionChecklistItem(TimeStampedUUIDModel, SoftDeleteModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="inspection_checklist_items",
    )
    inspection = models.ForeignKey(
        Inspection,
        on_delete=models.CASCADE,
        related_name="checklist_items",
    )
    area = models.CharField(max_length=150)
    condition = models.CharField(
        max_length=20,
        choices=InspectionCondition.choices,
        default=InspectionCondition.NOT_INSPECTED,
        db_index=True,
    )
    comments = models.TextField(blank=True, default="")
    required_action = models.TextField(blank=True, default="")
    position = models.PositiveSmallIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_inspection_checklist_items",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["position", "created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "inspection", "condition"]),
        ]

    def __str__(self):
        return f"{self.area} - {self.inspection}"

    def clean(self):
        super().clean()
        self.area = self.area.strip()
        self.comments = self.comments.strip()
        self.required_action = self.required_action.strip()
        errors = {}
        if not self.area:
            errors["area"] = "Area cannot be blank."
        if self.condition not in InspectionCondition.values:
            errors["condition"] = "Select a valid condition."
        if self.organization_id and not Organization.objects.filter(
            pk=self.organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            errors["organization"] = "Checklist items require an active organization."
        if self.inspection_id and not Inspection.objects.filter(
            pk=self.inspection_id,
            organization_id=self.organization_id,
            organization__is_active=True,
            organization__is_deleted=False,
        ).exists():
            errors["inspection"] = "Inspection must belong to this organization."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class InspectionChecklistPhoto(TimeStampedUUIDModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="inspection_checklist_photos",
    )
    inspection = models.ForeignKey(
        Inspection,
        on_delete=models.CASCADE,
        related_name="checklist_photos",
    )
    checklist_item = models.ForeignKey(
        InspectionChecklistItem,
        on_delete=models.CASCADE,
        related_name="photos",
    )
    file = models.FileField(
        upload_to=inspection_checklist_photo_upload_path,
        storage=PrivateStorage(),
        max_length=500,
    )
    original_filename = models.CharField(max_length=255)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="uploaded_inspection_checklist_photos",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "checklist_item"]),
        ]

    def clean(self):
        super().clean()
        self.original_filename = os.path.basename(
            self.original_filename.replace("\\", "/")
        )[:255]
        errors = {}
        if not self.original_filename:
            errors["original_filename"] = "Photo filename cannot be blank."
        if self.checklist_item_id and not InspectionChecklistItem.objects.filter(
            pk=self.checklist_item_id,
            inspection_id=self.inspection_id,
            organization_id=self.organization_id,
        ).exists():
            errors["checklist_item"] = (
                "Checklist item must belong to this inspection and organization."
            )
        if self.inspection_id and not Inspection.objects.filter(
            pk=self.inspection_id,
            organization_id=self.organization_id,
            organization__is_active=True,
            organization__is_deleted=False,
        ).exists():
            errors["inspection"] = "Inspection must belong to this organization."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class HandoverMeterType(models.TextChoices):
    ELECTRICITY = "ELECTRICITY", "Electricity"
    WATER = "WATER", "Water"
    GAS = "GAS", "Gas"
    OTHER = "OTHER", "Other"


class InspectionHandoverRecord(TimeStampedUUIDModel, SoftDeleteModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="inspection_handover_records",
    )
    inspection = models.OneToOneField(
        Inspection,
        on_delete=models.CASCADE,
        related_name="handover_record",
    )
    tenancy = models.ForeignKey(
        Tenancy,
        on_delete=models.PROTECT,
        related_name="inspection_handover_records",
    )
    key_count = models.PositiveSmallIntegerField(blank=True, null=True)
    key_notes = models.TextField(blank=True, default="")
    property_condition = models.TextField(blank=True, default="")
    damage_observations = models.TextField(blank=True, default="")
    tenant_acknowledgement_name = models.CharField(max_length=255, blank=True, default="")
    tenant_acknowledgement_notes = models.TextField(blank=True, default="")
    tenant_acknowledged_at = models.DateTimeField(blank=True, null=True)
    tenant_acknowledgement_recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="recorded_tenant_handover_acknowledgements",
        blank=True,
        null=True,
    )
    management_acknowledgement_notes = models.TextField(blank=True, default="")
    management_acknowledged_at = models.DateTimeField(blank=True, null=True)
    management_acknowledged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="management_handover_acknowledgements",
        blank=True,
        null=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_inspection_handover_records",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "tenancy"]),
        ]

    @property
    def tenant_acknowledged(self):
        return self.tenant_acknowledged_at is not None

    @property
    def management_acknowledged(self):
        return self.management_acknowledged_at is not None

    def __str__(self):
        return f"Handover for {self.inspection}"

    def clean(self):
        super().clean()
        self.key_notes = self.key_notes.strip()
        self.property_condition = self.property_condition.strip()
        self.damage_observations = self.damage_observations.strip()
        self.tenant_acknowledgement_name = self.tenant_acknowledgement_name.strip()
        self.tenant_acknowledgement_notes = self.tenant_acknowledgement_notes.strip()
        self.management_acknowledgement_notes = (
            self.management_acknowledgement_notes.strip()
        )
        errors = {}
        if self.organization_id and not Organization.objects.filter(
            pk=self.organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            errors["organization"] = "Handover records require an active organization."

        inspection = None
        if self.inspection_id:
            inspection = Inspection.objects.filter(
                pk=self.inspection_id,
                organization_id=self.organization_id,
                organization__is_active=True,
                organization__is_deleted=False,
            ).first()
            if not inspection:
                errors["inspection"] = "Inspection must belong to this organization."
            elif inspection.inspection_type not in {
                InspectionType.MOVE_IN,
                InspectionType.MOVE_OUT,
            }:
                errors["inspection"] = (
                    "Handover records require a move-in or move-out inspection."
                )
            elif not inspection.tenancy_id:
                errors["inspection"] = "Handover inspections must have a tenancy."

        if self.tenancy_id:
            tenancy = Tenancy.objects.filter(
                pk=self.tenancy_id,
                organization_id=self.organization_id,
                organization__is_active=True,
                organization__is_deleted=False,
            ).first()
            if not tenancy:
                errors["tenancy"] = "Tenancy must belong to this organization."
            elif inspection:
                if tenancy.property_id != inspection.property_id:
                    errors["tenancy"] = "Tenancy must belong to the inspection property."
                elif inspection.tenancy_id != self.tenancy_id:
                    errors["tenancy"] = (
                        "Handover tenancy must match the inspection tenancy."
                    )
                elif (
                    inspection.property_unit_id
                    and tenancy.property_unit_id
                    and inspection.property_unit_id != tenancy.property_unit_id
                ):
                    errors["tenancy"] = (
                        "Handover tenancy must match the inspection property unit."
                    )

        if self.tenant_acknowledged_at and not self.tenant_acknowledgement_name:
            errors["tenant_acknowledgement_name"] = (
                "Enter the name of the tenant who acknowledged the handover."
            )
        if errors:
            raise ValidationError(errors)

    def record_tenant_acknowledgement(self, name, notes, recorded_by):
        if self.tenant_acknowledged:
            raise ValidationError(
                {"tenant_acknowledged": "Tenant acknowledgement is already recorded."}
            )
        self.tenant_acknowledgement_name = name.strip()
        self.tenant_acknowledgement_notes = notes.strip()
        self.tenant_acknowledged_at = timezone.now()
        self.tenant_acknowledgement_recorded_by = recorded_by
        self.save(
            update_fields=[
                "tenant_acknowledgement_name",
                "tenant_acknowledgement_notes",
                "tenant_acknowledged_at",
                "tenant_acknowledgement_recorded_by",
                "updated_at",
            ]
        )

    def record_management_acknowledgement(self, notes, acknowledged_by):
        if self.management_acknowledged:
            raise ValidationError(
                {
                    "management_acknowledged": (
                        "Management acknowledgement is already recorded."
                    )
                }
            )
        self.management_acknowledgement_notes = notes.strip()
        self.management_acknowledged_at = timezone.now()
        self.management_acknowledged_by = acknowledged_by
        self.save(
            update_fields=[
                "management_acknowledgement_notes",
                "management_acknowledged_at",
                "management_acknowledged_by",
                "updated_at",
            ]
        )

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class HandoverMeterReading(TimeStampedUUIDModel, SoftDeleteModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="handover_meter_readings",
    )
    handover = models.ForeignKey(
        InspectionHandoverRecord,
        on_delete=models.CASCADE,
        related_name="meter_readings",
    )
    meter_type = models.CharField(max_length=16, choices=HandoverMeterType.choices)
    meter_identifier = models.CharField(max_length=100, blank=True, default="")
    reading = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        validators=[MinValueValidator(0)],
    )
    unit = models.CharField(max_length=24, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="recorded_handover_meter_readings",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["meter_type", "meter_identifier", "created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "handover", "meter_type"]),
        ]

    def clean(self):
        super().clean()
        self.meter_identifier = self.meter_identifier.strip()
        self.unit = self.unit.strip()
        self.notes = self.notes.strip()
        errors = {}
        if self.meter_type not in HandoverMeterType.values:
            errors["meter_type"] = "Select a valid meter type."
        if self.reading is not None and self.reading < 0:
            errors["reading"] = "Meter readings cannot be negative."
        if self.organization_id and not Organization.objects.filter(
            pk=self.organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            errors["organization"] = "Meter readings require an active organization."
        if self.handover_id and not InspectionHandoverRecord.objects.filter(
            pk=self.handover_id,
            organization_id=self.organization_id,
        ).exists():
            errors["handover"] = "Handover record must belong to this organization."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
