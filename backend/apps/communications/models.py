from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.properties.models import Building, Estate, Property
from common.models import SoftDeleteModel, TimeStampedUUIDModel


class AnnouncementType(models.TextChoices):
    GENERAL = "GENERAL", "General"
    WATER = "WATER", "Water"
    SECURITY = "SECURITY", "Security"
    MAINTENANCE = "MAINTENANCE", "Maintenance"
    COMMUNITY = "COMMUNITY", "Community"
    UTILITY = "UTILITY", "Utility"


class AnnouncementAudienceType(models.TextChoices):
    ALL_RESIDENTS = "ALL_RESIDENTS", "All residents"
    ESTATE = "ESTATE", "Estate"
    BUILDING = "BUILDING", "Building"
    PROPERTY = "PROPERTY", "Property"
    SELECTED_TENANTS = "SELECTED_TENANTS", "Selected tenants"


class AnnouncementStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    SCHEDULED = "SCHEDULED", "Scheduled"
    PUBLISHED = "PUBLISHED", "Published"


class NotificationCategory(models.TextChoices):
    RENT_DUE = "rent_due", "Rent due"
    TENANCY_EXPIRING = "tenancy_expiring", "Tenancy expiring"
    MAINTENANCE_UPDATES = "maintenance_updates", "Maintenance updates"
    ANNOUNCEMENTS = "announcements", "Announcements"


class Announcement(TimeStampedUUIDModel, SoftDeleteModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="announcements",
    )
    title = models.CharField(max_length=200)
    body = models.TextField()
    announcement_type = models.CharField(
        max_length=16,
        choices=AnnouncementType.choices,
        default=AnnouncementType.GENERAL,
        db_index=True,
    )
    audience_type = models.CharField(
        max_length=24,
        choices=AnnouncementAudienceType.choices,
        default=AnnouncementAudienceType.ALL_RESIDENTS,
        db_index=True,
    )
    estate = models.ForeignKey(
        Estate,
        on_delete=models.PROTECT,
        related_name="announcements",
        blank=True,
        null=True,
    )
    building = models.ForeignKey(
        Building,
        on_delete=models.PROTECT,
        related_name="announcements",
        blank=True,
        null=True,
    )
    property = models.ForeignKey(
        Property,
        on_delete=models.PROTECT,
        related_name="announcements",
        blank=True,
        null=True,
    )
    target_tenants = models.ManyToManyField(
        "tenants.Tenant",
        related_name="targeted_announcements",
        blank=True,
    )
    status = models.CharField(
        max_length=16,
        choices=AnnouncementStatus.choices,
        default=AnnouncementStatus.DRAFT,
        db_index=True,
    )
    scheduled_at = models.DateTimeField(blank=True, null=True)
    published_at = models.DateTimeField(blank=True, null=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_announcements",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["status", "scheduled_at"]),
        ]

    def clean(self):
        super().clean()
        self.title = self.title.strip()
        self.body = self.body.strip()
        errors = {}
        if not self.title:
            errors["title"] = "Announcement title cannot be blank."
        if not self.body:
            errors["body"] = "Announcement content cannot be blank."
        if self.announcement_type not in AnnouncementType.values:
            errors["announcement_type"] = "Select a valid announcement type."
        if self.audience_type not in AnnouncementAudienceType.values:
            errors["audience_type"] = "Select a valid announcement audience."
        if self.status not in AnnouncementStatus.values:
            errors["status"] = "Select a valid announcement status."

        if self.estate_id and not Estate.objects.filter(
            pk=self.estate_id,
            organization_id=self.organization_id,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        ).exists():
            errors["estate"] = "Estate must belong to the announcement organization."
        if self.building_id and not Building.objects.filter(
            pk=self.building_id,
            estate__organization_id=self.organization_id,
            estate__organization__is_active=True,
            estate__organization__is_deleted=False,
            estate__is_deleted=False,
            is_deleted=False,
        ).exists():
            errors["building"] = "Building must belong to the announcement organization."
        if self.property_id and not Property.objects.filter(
            pk=self.property_id,
            organization_id=self.organization_id,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        ).exists():
            errors["property"] = "Property must belong to the announcement organization."

        targets = {
            AnnouncementAudienceType.ALL_RESIDENTS: (),
            AnnouncementAudienceType.ESTATE: ("estate",),
            AnnouncementAudienceType.BUILDING: ("building",),
            AnnouncementAudienceType.PROPERTY: ("property",),
            AnnouncementAudienceType.SELECTED_TENANTS: (),
        }
        expected_targets = targets.get(self.audience_type, ())
        target_values = {
            "estate": self.estate_id,
            "building": self.building_id,
            "property": self.property_id,
        }
        for field, value in target_values.items():
            if (field in expected_targets and not value) or (
                field not in expected_targets and value
            ):
                errors[field] = "Audience target fields must match the selected audience."

        if self.status == AnnouncementStatus.SCHEDULED:
            if not self.scheduled_at:
                errors["scheduled_at"] = "Scheduled announcements need a publication time."
            if self.published_at:
                errors["published_at"] = "Scheduled announcements are not published yet."
        elif self.status == AnnouncementStatus.PUBLISHED:
            if not self.published_at:
                errors["published_at"] = "Published announcements need a publication time."
        elif self.status == AnnouncementStatus.DRAFT and self.published_at:
            errors["published_at"] = "Draft announcements cannot have a publication time."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class AnnouncementRead(TimeStampedUUIDModel):
    announcement = models.ForeignKey(
        Announcement,
        on_delete=models.CASCADE,
        related_name="resident_reads",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="announcement_reads",
    )
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["announcement", "user"],
                name="unique_announcement_read_per_user",
            ),
        ]


class Notification(TimeStampedUUIDModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    category = models.CharField(
        max_length=32,
        choices=NotificationCategory.choices,
        db_index=True,
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    action_url = models.CharField(max_length=500, blank=True, default="")
    read_at = models.DateTimeField(blank=True, null=True, db_index=True)
    dedupe_key = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "user", "-created_at"]),
            models.Index(fields=["organization", "user", "read_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user", "dedupe_key"],
                condition=models.Q(dedupe_key__isnull=False),
                name="unique_notification_dedupe_key_per_user_org",
            ),
        ]

    @property
    def is_read(self):
        return self.read_at is not None
