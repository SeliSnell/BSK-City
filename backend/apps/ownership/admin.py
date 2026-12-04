from django.contrib import admin
from .models import PropertyOwner


@admin.register(PropertyOwner)
class PropertyOwnerAdmin(admin.ModelAdmin):
    list_display = [
        "full_name_or_company_name",
        "owner_type",
        "managing_organization",
        "email",
        "phone",
        "is_deleted",
    ]
    list_filter = ["owner_type", "managing_organization", "is_deleted"]
    search_fields = [
        "full_name_or_company_name",
        "email",
        "phone",
        "identification_reference",
    ]
    readonly_fields = ["id", "created_at", "updated_at", "deleted_at"]
    ordering = ["full_name_or_company_name"]
