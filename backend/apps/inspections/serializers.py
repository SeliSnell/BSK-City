from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import serializers

from common.file_validation import MAX_FILE_SIZE, validate_image_upload

from apps.properties.models import Property, PropertyUnit
from apps.tenancies.models import Tenancy

from .models import (
    HandoverMeterReading,
    Inspection,
    InspectionChecklistItem,
    InspectionChecklistPhoto,
    InspectionHandoverRecord,
    InspectionStatus,
    InspectionType,
)

User = get_user_model()
MAX_INSPECTION_CHECKLIST_PHOTOS = 10


class InspectionSerializer(serializers.ModelSerializer):
    property_name = serializers.CharField(
        source="property.property_name",
        read_only=True,
    )
    property_reference = serializers.CharField(
        source="property.property_reference",
        read_only=True,
    )
    property_unit_name = serializers.CharField(
        source="property_unit.unit_name",
        read_only=True,
        allow_null=True,
    )
    property_unit_reference = serializers.CharField(
        source="property_unit.unit_reference",
        read_only=True,
        allow_null=True,
    )
    tenancy_reference = serializers.CharField(
        source="tenancy.agreement_reference",
        read_only=True,
        allow_null=True,
    )
    inspector_name = serializers.SerializerMethodField()
    inspector_email = serializers.EmailField(source="inspector.email", read_only=True)
    inspection_type_display = serializers.CharField(
        source="get_inspection_type_display",
        read_only=True,
    )
    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True,
    )
    property_unit = serializers.PrimaryKeyRelatedField(
        queryset=PropertyUnit.objects.none(),
        required=False,
        allow_null=True,
    )
    tenancy = serializers.PrimaryKeyRelatedField(
        queryset=Tenancy.objects.none(),
        required=False,
        allow_null=True,
    )
    inspector = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.none(),
        required=False,
    )

    class Meta:
        model = Inspection
        fields = [
            "id",
            "organization",
            "property",
            "property_name",
            "property_reference",
            "property_unit",
            "property_unit_name",
            "property_unit_reference",
            "tenancy",
            "tenancy_reference",
            "inspection_type",
            "inspection_type_display",
            "inspection_date",
            "inspector",
            "inspector_name",
            "inspector_email",
            "status",
            "status_display",
            "summary",
            "notes",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization",
            "property_name",
            "property_reference",
            "property_unit_name",
            "property_unit_reference",
            "tenancy_reference",
            "inspection_type_display",
            "inspector_name",
            "inspector_email",
            "status_display",
            "created_by",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "summary": {"required": False, "allow_blank": True},
            "notes": {"required": False, "allow_blank": True},
            "inspection_date": {"required": False},
            "status": {"required": False},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if not organization:
            return fields

        fields["property"].queryset = Property.objects.filter(
            organization=organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        )
        fields["property_unit"].queryset = PropertyUnit.objects.filter(
            property__organization=organization,
            property__organization__is_active=True,
            property__organization__is_deleted=False,
            property__is_deleted=False,
            is_deleted=False,
        )
        fields["tenancy"].queryset = Tenancy.objects.filter(
            organization=organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        )
        fields["inspector"].queryset = Inspection.get_inspector_queryset(
            organization.id
        )
        return fields

    def validate_inspection_type(self, value):
        if value not in InspectionType.values:
            raise serializers.ValidationError("Select a valid inspection type.")
        return value

    def validate_status(self, value):
        if value not in InspectionStatus.values:
            raise serializers.ValidationError("Select a valid inspection status.")
        return value

    def validate_summary(self, value):
        return value.strip()

    def validate_notes(self, value):
        return value.strip()

    def validate(self, attrs):
        property_record = attrs.get(
            "property",
            self.instance.property if self.instance else None,
        )
        property_unit = attrs.get(
            "property_unit",
            self.instance.property_unit if self.instance else None,
        )
        tenancy = attrs.get(
            "tenancy",
            self.instance.tenancy if self.instance else None,
        )
        if property_unit and property_record and property_unit.property_id != property_record.id:
            raise serializers.ValidationError(
                {"property_unit": "Unit must belong to the selected property."}
            )
        if tenancy and property_record and tenancy.property_id != property_record.id:
            raise serializers.ValidationError(
                {"tenancy": "Tenancy must belong to the selected property."}
            )
        if (
            tenancy
            and property_unit
            and tenancy.property_unit_id
            and tenancy.property_unit_id != property_unit.id
        ):
            raise serializers.ValidationError(
                {"tenancy": "Tenancy must match the selected property unit."}
            )
        return attrs

    def get_inspector_name(self, obj):
        return obj.inspector.full_name or obj.inspector.email

    def create(self, validated_data):
        request = self.context["request"]
        validated_data.setdefault("inspector", request.user)
        validated_data["organization"] = self.context["active_organization"]
        validated_data["created_by"] = request.user
        return super().create(validated_data)


class InspectionChecklistPhotoSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = InspectionChecklistPhoto
        fields = [
            "id",
            "original_filename",
            "uploaded_by_name",
            "created_at",
            "download_url",
        ]
        read_only_fields = fields

    def get_uploaded_by_name(self, obj):
        if not obj.uploaded_by:
            return None
        return obj.uploaded_by.full_name or obj.uploaded_by.email

    def get_download_url(self, obj):
        return reverse(
            "inspection-checklist-photo-download",
            kwargs={
                "inspection_id": obj.inspection_id,
                "item_id": obj.checklist_item_id,
                "photo_id": obj.id,
            },
        )


class InspectionChecklistItemSerializer(serializers.ModelSerializer):
    condition_display = serializers.CharField(
        source="get_condition_display",
        read_only=True,
    )
    photos = InspectionChecklistPhotoSerializer(many=True, read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = InspectionChecklistItem
        fields = [
            "id",
            "organization",
            "inspection",
            "area",
            "condition",
            "condition_display",
            "comments",
            "required_action",
            "position",
            "photos",
            "created_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization",
            "inspection",
            "condition_display",
            "photos",
            "created_by_name",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "comments": {"required": False, "allow_blank": True},
            "required_action": {"required": False, "allow_blank": True},
            "position": {"required": False},
        }

    def validate_area(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Enter a checklist area.")
        return value

    def validate_comments(self, value):
        return value.strip()

    def validate_required_action(self, value):
        return value.strip()

    def get_created_by_name(self, obj):
        if not obj.created_by:
            return None
        return obj.created_by.full_name or obj.created_by.email


class InspectionChecklistPhotoCreateSerializer(serializers.Serializer):
    photo = serializers.FileField()

    def validate_photo(self, photo):
        if photo.size > MAX_FILE_SIZE:
            raise serializers.ValidationError("Each photo must be 10 MB or smaller.")
        validate_image_upload(photo)
        return photo


class HandoverMeterReadingSerializer(serializers.ModelSerializer):
    meter_type_display = serializers.CharField(
        source="get_meter_type_display",
        read_only=True,
    )
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = HandoverMeterReading
        fields = [
            "id",
            "organization",
            "handover",
            "meter_type",
            "meter_type_display",
            "meter_identifier",
            "reading",
            "unit",
            "notes",
            "recorded_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization",
            "handover",
            "meter_type_display",
            "recorded_by_name",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "meter_identifier": {"required": False, "allow_blank": True},
            "unit": {"required": False, "allow_blank": True},
            "notes": {"required": False, "allow_blank": True},
        }

    def validate_meter_identifier(self, value):
        return value.strip()

    def validate_unit(self, value):
        return value.strip()

    def validate_notes(self, value):
        return value.strip()

    def get_recorded_by_name(self, obj):
        if not obj.recorded_by:
            return None
        return obj.recorded_by.full_name or obj.recorded_by.email


class InspectionHandoverRecordSerializer(serializers.ModelSerializer):
    inspection_type = serializers.CharField(
        source="inspection.inspection_type",
        read_only=True,
    )
    tenancy_reference = serializers.CharField(
        source="tenancy.agreement_reference",
        read_only=True,
    )
    tenant_name = serializers.SerializerMethodField()
    tenant_acknowledged = serializers.BooleanField(read_only=True)
    tenant_acknowledgement_recorded_by_name = serializers.SerializerMethodField()
    management_acknowledged = serializers.BooleanField(read_only=True)
    management_acknowledged_by_name = serializers.SerializerMethodField()
    meter_readings = HandoverMeterReadingSerializer(many=True, read_only=True)

    class Meta:
        model = InspectionHandoverRecord
        fields = [
            "id",
            "organization",
            "inspection",
            "inspection_type",
            "tenancy",
            "tenancy_reference",
            "tenant_name",
            "key_count",
            "key_notes",
            "property_condition",
            "damage_observations",
            "meter_readings",
            "tenant_acknowledged",
            "tenant_acknowledgement_name",
            "tenant_acknowledgement_notes",
            "tenant_acknowledged_at",
            "tenant_acknowledgement_recorded_by_name",
            "management_acknowledged",
            "management_acknowledgement_notes",
            "management_acknowledged_at",
            "management_acknowledged_by_name",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization",
            "inspection",
            "inspection_type",
            "tenancy",
            "tenancy_reference",
            "tenant_name",
            "meter_readings",
            "tenant_acknowledged",
            "tenant_acknowledgement_name",
            "tenant_acknowledgement_notes",
            "tenant_acknowledged_at",
            "tenant_acknowledgement_recorded_by_name",
            "management_acknowledged",
            "management_acknowledgement_notes",
            "management_acknowledged_at",
            "management_acknowledged_by_name",
            "created_by",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "key_count": {"required": False, "allow_null": True},
            "key_notes": {"required": False, "allow_blank": True},
            "property_condition": {"required": False, "allow_blank": True},
            "damage_observations": {"required": False, "allow_blank": True},
        }

    def validate_key_notes(self, value):
        return value.strip()

    def validate_property_condition(self, value):
        return value.strip()

    def validate_damage_observations(self, value):
        return value.strip()

    def get_tenant_name(self, obj):
        return str(obj.tenancy.tenant)

    def get_tenant_acknowledgement_recorded_by_name(self, obj):
        actor = obj.tenant_acknowledgement_recorded_by
        if not actor:
            return None
        return actor.full_name or actor.email

    def get_management_acknowledged_by_name(self, obj):
        actor = obj.management_acknowledged_by
        if not actor:
            return None
        return actor.full_name or actor.email


class TenantHandoverAcknowledgementSerializer(serializers.Serializer):
    acknowledged_by_name = serializers.CharField(max_length=255)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate_acknowledged_by_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "Enter the name of the tenant who acknowledged the handover."
            )
        return value

    def validate_notes(self, value):
        return value.strip()


class ManagementHandoverAcknowledgementSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate_notes(self, value):
        return value.strip()
