from django.contrib import admin
from .models import Building, Estate, Property, PropertyFile, PropertyUnit


@admin.register(Estate)
class EstateAdmin(admin.ModelAdmin):
    list_display = ["name", "reference_code", "organization", "estate_type", "status", "is_deleted"]
    list_filter = ["estate_type", "status", "organization", "is_deleted"]
    search_fields = ["name", "reference_code", "location", "region", "city"]
    readonly_fields = ["id", "created_at", "updated_at", "deleted_at"]
    ordering = ["name"]


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    list_display = ["name", "building_code", "estate", "building_type", "status", "is_deleted"]
    list_filter = ["building_type", "status", "estate", "is_deleted"]
    search_fields = ["name", "building_code", "estate__name"]
    readonly_fields = ["id", "created_at", "updated_at", "deleted_at"]
    ordering = ["estate__name", "name"]


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = [
        "property_name",
        "property_reference",
        "organization",
        "estate",
        "building",
        "property_type",
        "status",
        "occupancy_status",
    ]
    list_filter = [
        "property_type",
        "status",
        "listing_status",
        "occupancy_status",
        "organization",
        "estate",
        "is_deleted",
    ]
    search_fields = ["property_name", "property_reference", "address", "city"]
    readonly_fields = ["id", "created_at", "updated_at", "deleted_at"]
    ordering = ["property_name"]


@admin.register(PropertyUnit)
class PropertyUnitAdmin(admin.ModelAdmin):
    list_display = [
        "unit_name",
        "unit_reference",
        "property",
        "unit_type",
        "occupancy_status",
        "is_deleted",
    ]
    list_filter = ["unit_type", "occupancy_status", "property", "is_deleted"]
    search_fields = [
        "unit_name",
        "unit_reference",
        "property__property_name",
        "property__property_reference",
    ]
    readonly_fields = ["id", "created_at", "updated_at", "deleted_at"]
    ordering = ["property__property_name", "unit_reference"]


@admin.register(PropertyFile)
class PropertyFileAdmin(admin.ModelAdmin):
    list_display = [
        "original_filename",
        "file_type",
        "property",
        "created_at",
        "is_deleted",
    ]
    list_filter = ["file_type", "is_deleted", "created_at"]
    search_fields = [
        "original_filename",
        "description",
        "property__property_name",
        "property__property_reference",
    ]
    exclude = ["file"]
    readonly_fields = ["id", "created_at", "updated_at", "deleted_at"]
    ordering = ["-created_at"]
