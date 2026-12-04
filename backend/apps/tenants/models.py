import os
import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from common.models import SoftDeleteModel, TimeStampedUUIDModel
from apps.organizations.models import Organization
from apps.properties.storage import PrivateStorage


def tenant_photo_upload_path(instance, filename):
    extension = os.path.splitext(filename.replace("\\", "/"))[1].lower()
    return (
        f"{instance.organization_id}/tenants/{instance.pk}/"
        f"{uuid.uuid4().hex}{extension}"
    )


class TenantStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"
    FORMER = "FORMER", "Former"


class Tenant(TimeStampedUUIDModel, SoftDeleteModel):
    """An organization-scoped tenant profile that may exist before a login."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="tenants",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="tenant_profiles",
        blank=True,
        null=True,
    )
    tenant_reference = models.CharField(max_length=50)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=32, blank=True, default="")
    alternative_phone = models.CharField(max_length=32, blank=True, default="")
    emergency_contact_name = models.CharField(max_length=255, blank=True, default="")
    emergency_contact_phone = models.CharField(max_length=32, blank=True, default="")
    address = models.TextField(blank=True, default="")
    profile_photo = models.ImageField(
        upload_to=tenant_photo_upload_path,
        storage=PrivateStorage(),
        blank=True,
        null=True,
    )
    status = models.CharField(
        max_length=16,
        choices=TenantStatus.choices,
        default=TenantStatus.ACTIVE,
        db_index=True,
    )

    class Meta:
        ordering = ["last_name", "first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "tenant_reference"],
                condition=models.Q(is_deleted=False),
                name="unique_active_tenant_reference_per_org",
            ),
            models.CheckConstraint(
                condition=~models.Q(tenant_reference=""),
                name="tenant_reference_not_blank",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "last_name", "first_name"]),
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name}".strip()

    def clean(self):
        super().clean()
        self.tenant_reference = self.tenant_reference.strip().upper()
        self.first_name = self.first_name.strip()
        self.last_name = self.last_name.strip()
        self.email = self.email.strip().lower()
        self.phone = self.phone.strip()
        self.alternative_phone = self.alternative_phone.strip()
        self.emergency_contact_name = self.emergency_contact_name.strip()
        self.emergency_contact_phone = self.emergency_contact_phone.strip()
        self.address = self.address.strip()

        errors = {}
        if not self.tenant_reference:
            errors["tenant_reference"] = "Tenant reference cannot be blank."
        elif self.organization_id:
            duplicate_reference = Tenant.objects.filter(
                organization_id=self.organization_id,
                tenant_reference__iexact=self.tenant_reference,
            )
            if self.pk:
                duplicate_reference = duplicate_reference.exclude(pk=self.pk)
            if duplicate_reference.exists():
                errors["tenant_reference"] = (
                    "A tenant with this reference already exists in this organization."
                )
        if not self.first_name:
            errors["first_name"] = "First name cannot be blank."
        if not self.last_name:
            errors["last_name"] = "Last name cannot be blank."
        if self.organization_id and not Organization.objects.filter(
            pk=self.organization_id,
            is_active=True,
            is_deleted=False,
        ).exists():
            errors["organization"] = "Tenant profiles require an active organization."
        if self.status not in TenantStatus.values:
            errors["status"] = "Select a valid tenant status."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class Occupant(TimeStampedUUIDModel, SoftDeleteModel):
    """An additional household member associated with a tenancy."""

    tenancy = models.ForeignKey(
        "tenancies.Tenancy",
        on_delete=models.CASCADE,
        related_name="occupants",
    )
    full_name = models.CharField(max_length=255)
    relationship = models.CharField(max_length=100)
    contact_number = models.CharField(max_length=32, blank=True, default="")
    is_primary_contact = models.BooleanField(default=False)
    is_authorized_occupant = models.BooleanField(default=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenancy"],
                condition=models.Q(
                    is_deleted=False,
                    is_primary_contact=True,
                ),
                name="unique_active_primary_occupant_contact_per_tenancy",
            ),
        ]
        indexes = [
            models.Index(fields=["tenancy", "is_authorized_occupant"]),
        ]

    def __str__(self):
        return self.full_name

    def clean(self):
        super().clean()
        self.full_name = self.full_name.strip()
        self.relationship = self.relationship.strip()
        self.contact_number = self.contact_number.strip()
        self.notes = self.notes.strip()
        errors = {}
        if not self.full_name:
            errors["full_name"] = "Occupant name cannot be blank."
        if not self.relationship:
            errors["relationship"] = "Relationship cannot be blank."
        if self.tenancy_id and not self.tenancy.__class__.objects.filter(
            pk=self.tenancy_id,
            is_deleted=False,
            organization__is_active=True,
            organization__is_deleted=False,
        ).exists():
            errors["tenancy"] = "Occupant must be linked to an active tenancy."
        if self.tenancy_id and self.is_primary_contact:
            primary_contact = Occupant.objects.filter(
                tenancy_id=self.tenancy_id,
                is_primary_contact=True,
                is_deleted=False,
            )
            if self.pk:
                primary_contact = primary_contact.exclude(pk=self.pk)
            if primary_contact.exists():
                errors["is_primary_contact"] = (
                    "A tenancy can have only one primary occupant contact."
                )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
