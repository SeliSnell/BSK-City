import os
import uuid

from django.core.exceptions import ValidationError
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.properties.models import Property, PropertyUnit
from apps.properties.storage import PrivateStorage
from apps.tenancies.models import Tenancy, TenancyStatus
from apps.tenants.models import Tenant
from common.models import SoftDeleteModel, TimeStampedUUIDModel


def maintenance_photo_upload_path(instance, filename):
    extension = os.path.splitext(filename.replace("\\", "/"))[1].lower()
    request = instance.maintenance_request
    return (
        f"{request.organization_id}/maintenance/{request.pk}/"
        f"{uuid.uuid4().hex}{extension}"
    )


def work_order_photo_upload_path(instance, filename):
    extension = os.path.splitext(filename.replace("\\", "/"))[1].lower()
    return (
        f"{instance.organization_id}/work-orders/{instance.work_order_id}/"
        f"{instance.phase.lower()}/{uuid.uuid4().hex}{extension}"
    )


class MaintenanceRequestCategory(models.TextChoices):
    PLUMBING = "PLUMBING", "Plumbing"
    ELECTRICAL = "ELECTRICAL", "Electrical"
    STRUCTURAL = "STRUCTURAL", "Structural"
    AIR_CONDITIONING = "AIR_CONDITIONING", "Air conditioning"
    DOORS_WINDOWS = "DOORS_WINDOWS", "Doors and windows"
    PAINTING = "PAINTING", "Painting"
    SECURITY = "SECURITY", "Security"
    LANDSCAPING = "LANDSCAPING", "Landscaping"
    GENERAL = "GENERAL", "General"
    OTHER = "OTHER", "Other"


class MaintenanceRequestStatus(models.TextChoices):
    SUBMITTED = "SUBMITTED", "Submitted"
    UNDER_REVIEW = "UNDER_REVIEW", "Under review"
    APPROVED = "APPROVED", "Approved"
    ASSIGNED = "ASSIGNED", "Assigned"
    IN_PROGRESS = "IN_PROGRESS", "In progress"
    ON_HOLD = "ON_HOLD", "On hold"
    COMPLETED = "COMPLETED", "Completed"
    CONFIRMED = "CONFIRMED", "Confirmed"
    REJECTED = "REJECTED", "Rejected"
    REOPENED = "REOPENED", "Reopened"


class MaintenanceRequestUpdateAuthorType(models.TextChoices):
    RESIDENT = "RESIDENT", "Resident"
    MANAGEMENT = "MANAGEMENT", "Estate management"
    SYSTEM = "SYSTEM", "System"


class MaintenanceRequest(TimeStampedUUIDModel, SoftDeleteModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="maintenance_requests",
    )
    tenancy = models.ForeignKey(
        Tenancy,
        on_delete=models.PROTECT,
        related_name="maintenance_requests",
    )
    property = models.ForeignKey(
        Property,
        on_delete=models.PROTECT,
        related_name="maintenance_requests",
    )
    property_unit = models.ForeignKey(
        PropertyUnit,
        on_delete=models.PROTECT,
        related_name="maintenance_requests",
        blank=True,
        null=True,
    )
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name="maintenance_requests",
    )
    category = models.CharField(
        max_length=24,
        choices=MaintenanceRequestCategory.choices,
        db_index=True,
    )
    description = models.TextField()
    preferred_access_time = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(
        max_length=16,
        choices=MaintenanceRequestStatus.choices,
        default=MaintenanceRequestStatus.SUBMITTED,
        db_index=True,
    )

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["tenancy", "created_at"]),
        ]

    def clean(self):
        super().clean()
        self.description = self.description.strip()
        self.preferred_access_time = self.preferred_access_time.strip()
        errors = {}
        if not self.description:
            errors["description"] = "Describe the maintenance issue."
        if self.category not in MaintenanceRequestCategory.values:
            errors["category"] = "Select a valid maintenance category."
        if self.status not in MaintenanceRequestStatus.values:
            errors["status"] = "Select a valid request status."

        if self.organization_id and not Organization.objects.filter(
            pk=self.organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            errors["organization"] = "Maintenance requests require an active organization."

        if self.tenancy_id:
            tenancy = Tenancy.objects.filter(
                pk=self.tenancy_id,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            ).first()
            if not tenancy:
                errors["tenancy"] = "Select an active tenancy."
            else:
                if self.organization_id and tenancy.organization_id != self.organization_id:
                    errors["tenancy"] = "Tenancy must belong to the request organization."
                if self.tenant_id and tenancy.tenant_id != self.tenant_id:
                    errors["tenant"] = "Tenant must be linked to the selected tenancy."
                if self.property_id and tenancy.property_id != self.property_id:
                    errors["property"] = "Property must belong to the selected tenancy."
                if self.property_unit_id != tenancy.property_unit_id:
                    errors["property_unit"] = "Unit must match the selected tenancy."

        if self.tenant_id and not Tenant.objects.filter(
            pk=self.tenant_id,
            organization_id=self.organization_id,
            is_deleted=False,
        ).exists():
            errors["tenant"] = "Tenant must belong to the request organization."
        if self.property_id and not Property.objects.filter(
            pk=self.property_id,
            organization_id=self.organization_id,
            is_deleted=False,
        ).exists():
            errors["property"] = "Property must belong to the request organization."
        if self.property_unit_id and not PropertyUnit.objects.filter(
            pk=self.property_unit_id,
            property_id=self.property_id,
            is_deleted=False,
        ).exists():
            errors["property_unit"] = "Unit must belong to the request property."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class MaintenanceRequestPhoto(TimeStampedUUIDModel):
    maintenance_request = models.ForeignKey(
        MaintenanceRequest,
        on_delete=models.CASCADE,
        related_name="photos",
    )
    file = models.FileField(
        upload_to=maintenance_photo_upload_path,
        storage=PrivateStorage(),
    )
    original_filename = models.CharField(max_length=255)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return self.original_filename


class MaintenanceRequestUpdate(TimeStampedUUIDModel):
    maintenance_request = models.ForeignKey(
        MaintenanceRequest,
        on_delete=models.CASCADE,
        related_name="updates",
    )
    status = models.CharField(
        max_length=16,
        choices=MaintenanceRequestStatus.choices,
    )
    response = models.CharField(max_length=2000)
    author_type = models.CharField(
        max_length=16,
        choices=MaintenanceRequestUpdateAuthorType.choices,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="maintenance_request_updates",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["created_at", "id"]

    def clean(self):
        super().clean()
        self.response = self.response.strip()
        if not self.response:
            raise ValidationError({"response": "A response cannot be blank."})
        if self.status not in MaintenanceRequestStatus.values:
            raise ValidationError({"status": "Select a valid request status."})
        if self.author_type not in MaintenanceRequestUpdateAuthorType.values:
            raise ValidationError({"author_type": "Select a valid update author type."})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.maintenance_request_id} — {self.get_status_display()}"


class ContractorStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"


class Contractor(TimeStampedUUIDModel, SoftDeleteModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="contractors",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="contractor_profiles",
        blank=True,
        null=True,
    )
    name = models.CharField(max_length=255)
    company_name = models.CharField(max_length=255, blank=True, default="")
    service_category = models.CharField(
        max_length=24,
        choices=MaintenanceRequestCategory.choices,
        db_index=True,
    )
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=32, blank=True, default="")
    status = models.CharField(
        max_length=8,
        choices=ContractorStatus.choices,
        default=ContractorStatus.ACTIVE,
        db_index=True,
    )

    class Meta:
        ordering = ["name", "id"]
        indexes = [
            models.Index(fields=["organization", "service_category"]),
            models.Index(fields=["organization", "status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user"],
                condition=models.Q(is_deleted=False, user__isnull=False),
                name="unique_active_contractor_user",
            )
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        self.name = self.name.strip()
        self.company_name = self.company_name.strip()
        self.email = self.email.strip().lower()
        self.phone = self.phone.strip()
        errors = {}
        if not self.name:
            errors["name"] = "Contractor name cannot be blank."
        if self.service_category not in MaintenanceRequestCategory.values:
            errors["service_category"] = "Select a valid service category."
        if self.status not in ContractorStatus.values:
            errors["status"] = "Select a valid contractor status."
        if self.organization_id and not Organization.objects.filter(
            pk=self.organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            errors["organization"] = "Contractors require an active organization."
        current_user_id = None
        if self.pk:
            previous_user_id = (
                Contractor.all_objects.filter(pk=self.pk)
                .values_list("user_id", flat=True)
                .first()
            )
            current_user_id = previous_user_id
            if (
                previous_user_id != self.user_id
                and self.assigned_maintenance_work_orders.filter(is_deleted=False).exists()
            ):
                errors["user"] = (
                    "The linked user cannot be changed while work orders are assigned."
                )
        if self.user_id and (self._state.adding or current_user_id != self.user_id):
            if not OrganizationMembership.objects.filter(
                organization_id=self.organization_id,
                user_id=self.user_id,
                role=MembershipRole.CONTRACTOR,
                status=MembershipStatus.ACTIVE,
                is_deleted=False,
                user__is_active=True,
            ).exists():
                errors["user"] = (
                    "The linked user must have an active contractor membership "
                    "in this organization."
                )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class WorkOrderPriority(models.TextChoices):
    LOW = "LOW", "Low"
    MEDIUM = "MEDIUM", "Medium"
    HIGH = "HIGH", "High"
    URGENT = "URGENT", "Urgent"


class WorkOrderStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    SCHEDULED = "SCHEDULED", "Scheduled"
    IN_PROGRESS = "IN_PROGRESS", "In progress"
    ON_HOLD = "ON_HOLD", "On hold"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"


class WorkOrder(TimeStampedUUIDModel, SoftDeleteModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="maintenance_work_orders",
    )
    maintenance_request = models.OneToOneField(
        MaintenanceRequest,
        on_delete=models.PROTECT,
        related_name="work_order",
    )
    work_order_reference = models.CharField(max_length=32, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    priority = models.CharField(
        max_length=8,
        choices=WorkOrderPriority.choices,
        default=WorkOrderPriority.MEDIUM,
        db_index=True,
    )
    status = models.CharField(
        max_length=16,
        choices=WorkOrderStatus.choices,
        default=WorkOrderStatus.DRAFT,
        db_index=True,
    )
    scheduled_date = models.DateField(blank=True, null=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="assigned_maintenance_work_orders",
        blank=True,
        null=True,
    )
    assigned_contractor = models.ForeignKey(
        Contractor,
        on_delete=models.SET_NULL,
        related_name="assigned_maintenance_work_orders",
        blank=True,
        null=True,
    )
    assigned_at = models.DateTimeField(blank=True, null=True)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="maintenance_work_order_assignments",
        blank=True,
        null=True,
    )
    started_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    completion_notes = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_maintenance_work_orders",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["maintenance_request", "status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "work_order_reference"],
                condition=models.Q(is_deleted=False),
                name="unique_active_work_order_reference",
            )
        ]

    def clean(self):
        super().clean()
        self.title = self.title.strip()
        self.description = self.description.strip()
        if not self.title:
            raise ValidationError({"title": "A work order title is required."})
        if self.priority not in WorkOrderPriority.values:
            raise ValidationError({"priority": "Select a valid work order priority."})
        if self.status not in WorkOrderStatus.values:
            raise ValidationError({"status": "Select a valid work order status."})
        if self.maintenance_request_id:
            if self.maintenance_request.organization_id != self.organization_id:
                raise ValidationError(
                    {"maintenance_request": "The request must belong to this organization."}
                )
        if self.assigned_contractor_id:
            contractor = Contractor.all_objects.filter(
                pk=self.assigned_contractor_id,
            ).first()
            if not contractor or contractor.organization_id != self.organization_id:
                raise ValidationError(
                    {"assigned_contractor": "Contractor must belong to this organization."}
                )
            if not contractor.user_id or contractor.user_id != self.assigned_to_id:
                raise ValidationError(
                    {"assigned_contractor": "Contractor and assigned user must match."}
                )

    def save(self, *args, **kwargs):
        self.clean()
        if not self.work_order_reference:
            while True:
                candidate = f"WO-{uuid.uuid4().hex[:8].upper()}"
                if not WorkOrder.objects.filter(
                    organization_id=self.organization_id,
                    work_order_reference=candidate,
                    is_deleted=False,
                ).exists():
                    self.work_order_reference = candidate
                    break
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.work_order_reference} - {self.title}"


class WorkOrderUpdate(TimeStampedUUIDModel):
    work_order = models.ForeignKey(
        WorkOrder,
        on_delete=models.CASCADE,
        related_name="updates",
    )
    status = models.CharField(
        max_length=16,
        choices=WorkOrderStatus.choices,
    )
    notes = models.CharField(max_length=2000)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="maintenance_work_order_updates",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["created_at", "id"]

    def clean(self):
        super().clean()
        self.notes = self.notes.strip()
        if not self.notes:
            raise ValidationError({"notes": "Add a note for this work-order update."})
        if self.status not in WorkOrderStatus.values:
            raise ValidationError({"status": "Select a valid work-order status."})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class WorkOrderCostCategory(models.TextChoices):
    LABOUR = "LABOUR", "Labour"
    MATERIALS = "MATERIALS", "Materials"
    OTHER = "OTHER", "Other"


class WorkOrderCost(TimeStampedUUIDModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="maintenance_work_order_costs",
    )
    work_order = models.ForeignKey(
        WorkOrder,
        on_delete=models.CASCADE,
        related_name="cost_entries",
    )
    category = models.CharField(
        max_length=12,
        choices=WorkOrderCostCategory.choices,
        db_index=True,
    )
    description = models.CharField(max_length=500)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10)
    incurred_on = models.DateField(default=timezone.localdate)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="maintenance_work_order_costs",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-incurred_on", "-created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "work_order", "category"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="work_order_cost_amount_positive",
            )
        ]

    def clean(self):
        super().clean()
        self.description = self.description.strip()
        self.currency = self.currency.strip().upper()
        errors = {}
        if self.category not in WorkOrderCostCategory.values:
            errors["category"] = "Select a valid work-order cost category."
        if not self.description:
            errors["description"] = "Describe this work-order cost."
        if self.amount is None or self.amount <= 0:
            errors["amount"] = "Cost amount must be greater than zero."
        if self.work_order_id and self.organization_id != self.work_order.organization_id:
            errors["work_order"] = "Work order must belong to this organization."
        if self.organization_id and self.currency != self.organization.currency:
            errors["currency"] = "Cost currency must match the organization currency."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class WorkOrderPhotoPhase(models.TextChoices):
    BEFORE = "BEFORE", "Before"
    AFTER = "AFTER", "After"


class WorkOrderPhoto(TimeStampedUUIDModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="maintenance_work_order_photos",
    )
    work_order = models.ForeignKey(
        WorkOrder,
        on_delete=models.CASCADE,
        related_name="photos",
    )
    phase = models.CharField(max_length=8, choices=WorkOrderPhotoPhase.choices)
    file = models.FileField(
        upload_to=work_order_photo_upload_path,
        storage=PrivateStorage(),
        max_length=500,
    )
    original_filename = models.CharField(max_length=255)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="uploaded_work_order_photos",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["phase", "created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "work_order", "phase"]),
        ]

    def clean(self):
        super().clean()
        self.original_filename = os.path.basename(
            self.original_filename.replace("\\", "/")
        )[:255]
        errors = {}
        if self.phase not in WorkOrderPhotoPhase.values:
            errors["phase"] = "Select before or after for this photo."
        if not self.original_filename:
            errors["original_filename"] = "Photo filename cannot be blank."
        if self.work_order_id and self.organization_id != self.work_order.organization_id:
            errors["work_order"] = "Work order must belong to this organization."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
