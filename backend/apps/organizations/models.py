from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from common.models import TimeStampedUUIDModel, SoftDeleteModel


class OrganizationType(models.TextChoices):
    PROPERTY_DEVELOPER = "PROPERTY_DEVELOPER", "Property Developer"
    PROPERTY_MANAGEMENT_COMPANY = "PROPERTY_MANAGEMENT_COMPANY", "Property Management Company"
    PROPERTY_OWNER = "PROPERTY_OWNER", "Property Owner"
    OTHER = "OTHER", "Other"


class SubscriptionStatus(models.TextChoices):
    TRIAL = "TRIAL", "Trial"
    ACTIVE = "ACTIVE", "Active"
    PAST_DUE = "PAST_DUE", "Past Due"
    SUSPENDED = "SUSPENDED", "Suspended"
    CANCELLED = "CANCELLED", "Cancelled"


from .roles import MembershipRole, MembershipStatus


class Organization(TimeStampedUUIDModel, SoftDeleteModel):
    """
    Organization model representing independent real estate entities,
    property developers, property management firms, and portfolio owners.
    Serves as the root boundary for multi-tenant data isolation.
    """

    name = models.CharField(
        max_length=255,
        verbose_name="Organization Name",
        help_text="Official name of the company or estate organization.",
    )
    slug = models.SlugField(
        max_length=255,
        unique=True,
        db_index=True,
        blank=True,
        verbose_name="Slug",
        help_text="Unique URL-friendly identifier for the organization.",
    )
    organization_type = models.CharField(
        max_length=50,
        choices=OrganizationType.choices,
        default=OrganizationType.PROPERTY_DEVELOPER,
        verbose_name="Organization Type",
        db_index=True,
        help_text="Operational category of the organization.",
    )
    logo = models.ImageField(
        upload_to="organizations/logos/%Y/%m/",
        null=True,
        blank=True,
        verbose_name="Organization Logo",
        help_text="Brand logo image.",
    )
    email = models.EmailField(
        max_length=255,
        blank=True,
        default="",
        verbose_name="Contact Email",
        help_text="Primary business email for official notices.",
    )
    phone = models.CharField(
        max_length=32,
        blank=True,
        default="",
        verbose_name="Contact Phone",
        help_text="Primary business phone number.",
    )
    address = models.TextField(
        blank=True,
        default="",
        verbose_name="Physical Address",
        help_text="Physical office address or headquarters location.",
    )
    country = models.CharField(
        max_length=100,
        default="Ghana",
        verbose_name="Country",
        help_text="Country of primary operation.",
    )
    currency = models.CharField(
        max_length=10,
        default="GHS",
        verbose_name="Currency Code",
        help_text="Default 3-letter currency code (e.g. GHS, USD).",
    )
    timezone = models.CharField(
        max_length=64,
        default="Africa/Accra",
        verbose_name="Timezone",
        help_text="IANA timezone identifier (e.g. Africa/Accra).",
    )
    subscription_status = models.CharField(
        max_length=32,
        choices=SubscriptionStatus.choices,
        default=SubscriptionStatus.ACTIVE,
        verbose_name="Subscription Status",
        db_index=True,
        help_text="Current platform subscription tier or standing.",
    )
    is_active = models.BooleanField(
        default=True,
        db_index=True,
        verbose_name="Active Status",
        help_text="Designates whether this organization is currently active on the platform.",
    )

    class Meta:
        verbose_name = "Organization"
        verbose_name_plural = "Organizations"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.currency:
            self.currency = self.currency.strip().upper()
        if self.timezone:
            self.timezone = self.timezone.strip()

    def save(self, *args, **kwargs):
        self.clean()
        if not self.slug:
            base_slug = slugify(self.name) if self.name else "org"
            slug = base_slug
            counter = 1
            # Avoid collisions with existing slugs
            while Organization.all_objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)


class OrganizationMembership(TimeStampedUUIDModel, SoftDeleteModel):
    """
    OrganizationMembership model linking users to organizations with assigned roles and status.
    Supports multi-tenant membership where a user can belong to multiple organizations.
    """

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="memberships",
        verbose_name="Organization",
        help_text="The organization this membership belongs to.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
        verbose_name="User",
        help_text="The user assigned to this organization.",
    )
    role = models.CharField(
        max_length=32,
        choices=MembershipRole.choices,
        default=MembershipRole.ORG_ADMIN,
        verbose_name="Role",
        db_index=True,
        help_text="The user's access role within this organization.",
    )
    status = models.CharField(
        max_length=32,
        choices=MembershipStatus.choices,
        default=MembershipStatus.ACTIVE,
        verbose_name="Membership Status",
        db_index=True,
        help_text="Current standing of this membership (e.g. Active, Pending, Suspended).",
    )
    joined_at = models.DateTimeField(
        default=timezone.now,
        verbose_name="Joined At",
        help_text="Timestamp when the user accepted membership or was added.",
    )
    is_default = models.BooleanField(
        default=False,
        verbose_name="Default Organization",
        help_text="Designates this organization as the user's primary/default workspace.",
    )

    class Meta:
        verbose_name = "Organization Membership"
        verbose_name_plural = "Organization Memberships"
        ordering = ["-joined_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user"],
                condition=models.Q(is_deleted=False),
                name="unique_active_organization_user_membership",
            )
        ]

    def __str__(self):
        return f"{self.user.email} - {self.organization.name} ({self.get_role_display()})"

    @property
    def is_active_member(self):
        """Check if membership is currently active and organization is active and not deleted."""
        return (
            self.status == MembershipStatus.ACTIVE
            and not self.is_deleted
            and self.organization.is_active
            and not self.organization.is_deleted
        )

    def save(self, *args, **kwargs):
        # If set as default, clear default flag from other active memberships of this user
        if self.is_default:
            OrganizationMembership.objects.filter(
                user=self.user,
                is_default=True,
            ).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)


