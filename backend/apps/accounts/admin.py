from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import PortalSessionToken, User


@admin.register(PortalSessionToken)
class PortalSessionTokenAdmin(admin.ModelAdmin):
    list_display = ("key", "user", "portal", "created")
    list_filter = ("portal", "created")
    search_fields = ("user__email", "key")
    readonly_fields = ("key", "user", "portal", "created")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin configuration for custom User model."""

    list_display = (
        "email",
        "first_name",
        "last_name",
        "phone_number",
        "is_active",
        "is_staff",
        "is_superuser",
        "date_joined",
    )
    list_filter = ("is_active", "is_staff", "is_superuser", "is_email_verified", "date_joined")
    search_fields = ("email", "first_name", "last_name", "phone_number")
    ordering = ("-date_joined",)

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Personal Information",
            {"fields": ("first_name", "last_name", "phone_number", "avatar")},
        ),
        (
            "Permissions & Verification",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "is_email_verified",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (
            "Timestamps",
            {"fields": ("date_joined", "created_at", "updated_at")},
        ),
    )

    readonly_fields = ("date_joined", "created_at", "updated_at")

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "password1",
                    "password2",
                    "first_name",
                    "last_name",
                    "phone_number",
                    "is_active",
                    "is_staff",
                ),
            },
        ),
    )

