from django.contrib import admin
from .models import Organization, OrganizationMembership


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "slug",
        "organization_type",
        "country",
        "currency",
        "timezone",
        "subscription_status",
        "is_active",
        "is_deleted",
        "created_at",
    ]
    list_filter = [
        "organization_type",
        "is_active",
        "subscription_status",
        "country",
        "is_deleted",
    ]
    search_fields = ["name", "slug", "email", "phone"]
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ["id", "created_at", "updated_at", "deleted_at"]
    ordering = ["name"]


@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "organization",
        "role",
        "status",
        "is_default",
        "is_deleted",
        "joined_at",
    ]
    list_filter = [
        "role",
        "status",
        "is_default",
        "is_deleted",
        "organization",
    ]
    search_fields = [
        "user__email",
        "user__first_name",
        "user__last_name",
        "organization__name",
    ]
    readonly_fields = ["id", "joined_at", "created_at", "updated_at", "deleted_at"]
    ordering = ["-joined_at"]
