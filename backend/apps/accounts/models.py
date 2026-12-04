import uuid
import secrets
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.conf import settings
from django.db import models
from django.utils import timezone
from common.models import TimeStampedUUIDModel
from .managers import CustomUserManager


def generate_portal_token():
    return secrets.token_hex(20)


class User(AbstractBaseUser, PermissionsMixin, TimeStampedUUIDModel):
    """
    Custom user model for the BSK City Property Management Platform.
    Uses email as the unique identifier for authentication.
    """

    email = models.EmailField(
        verbose_name="Email Address",
        unique=True,
        db_index=True,
        max_length=255,
        help_text="Primary email address used for login and notifications.",
    )
    first_name = models.CharField(
        verbose_name="First Name",
        max_length=150,
        blank=True,
        default="",
    )
    last_name = models.CharField(
        verbose_name="Last Name",
        max_length=150,
        blank=True,
        default="",
    )
    phone_number = models.CharField(
        verbose_name="Phone Number",
        max_length=32,
        blank=True,
        default="",
        help_text="Primary contact phone number (e.g. +233 24 000 0000).",
    )
    avatar = models.ImageField(
        verbose_name="Avatar / Profile Picture",
        upload_to="avatars/%Y/%m/",
        null=True,
        blank=True,
    )
    is_active = models.BooleanField(
        verbose_name="Active",
        default=True,
        help_text="Designates whether this user should be treated as active.",
    )
    is_staff = models.BooleanField(
        verbose_name="Staff Status",
        default=False,
        help_text="Designates whether the user can log into this admin site.",
    )
    is_email_verified = models.BooleanField(
        verbose_name="Email Verified",
        default=False,
        help_text="Designates whether the user has verified their email address.",
    )
    date_joined = models.DateTimeField(
        verbose_name="Date Joined",
        default=timezone.now,
    )

    objects = CustomUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["-date_joined"]

    def __str__(self):
        return self.email

    @property
    def full_name(self):
        """Return the user's full name, or their email if name is empty."""
        name = f"{self.first_name} {self.last_name}".strip()
        return name if name else self.email

    @property
    def short_name(self):
        """Return the user's first name, or email prefix."""
        return self.first_name if self.first_name else self.email.split("@")[0]


class PortalSessionToken(models.Model):
    class Portal(models.TextChoices):
        MANAGEMENT = "management", "Management"
        OPERATIONS = "operations", "Operations"
        RESIDENT = "resident", "Resident"

    key = models.CharField(max_length=40, primary_key=True, default=generate_portal_token)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="portal_session_tokens",
    )
    portal = models.CharField(max_length=16, choices=Portal.choices)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]


class ResidentNotificationPreference(TimeStampedUUIDModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resident_notification_preferences",
    )
    rent_due = models.BooleanField(
        default=True,
        help_text="Receive in-app rent due notifications.",
    )
    tenancy_expiring = models.BooleanField(
        default=True,
        help_text="Receive in-app tenancy expiry notifications.",
    )
    maintenance_updates = models.BooleanField(
        default=True,
        help_text="Receive in-app maintenance updates.",
    )
    announcements = models.BooleanField(
        default=True,
        help_text="Receive in-app estate announcements.",
    )

    class Meta:
        verbose_name = "Resident notification preference"
        verbose_name_plural = "Resident notification preferences"

    def __str__(self):
        return f"Notification preferences for {self.user}"

