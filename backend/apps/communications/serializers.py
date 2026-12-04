from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from apps.properties.models import Building, Estate, Property
from apps.tenancies.models import Tenancy, TenancyStatus
from apps.tenants.models import Tenant, TenantStatus

from .models import (
    Announcement,
    AnnouncementAudienceType,
    AnnouncementType,
)


class ResidentAnnouncementSerializer(serializers.ModelSerializer):
    announcement_type_display = serializers.CharField(
        source="get_announcement_type_display",
        read_only=True,
    )
    audience_type_display = serializers.CharField(
        source="get_audience_type_display",
        read_only=True,
    )
    estate_name = serializers.CharField(source="estate.name", read_only=True, allow_null=True)
    building_name = serializers.CharField(
        source="building.name",
        read_only=True,
        allow_null=True,
    )
    property_name = serializers.CharField(
        source="property.property_name",
        read_only=True,
        allow_null=True,
    )
    is_read = serializers.BooleanField(read_only=True)
    read_at = serializers.DateTimeField(read_only=True, allow_null=True)

    class Meta:
        model = Announcement
        fields = [
            "id",
            "title",
            "body",
            "announcement_type",
            "announcement_type_display",
            "audience_type",
            "audience_type_display",
            "estate_name",
            "building_name",
            "property_name",
            "published_at",
            "is_read",
            "read_at",
        ]


class AnnouncementSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(source="organization.id", read_only=True)
    announcement_type_display = serializers.CharField(
        source="get_announcement_type_display",
        read_only=True,
    )
    audience_type_display = serializers.CharField(
        source="get_audience_type_display",
        read_only=True,
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    estate_id = serializers.PrimaryKeyRelatedField(
        source="estate",
        queryset=Estate.objects.none(),
        required=False,
        allow_null=True,
    )
    building_id = serializers.PrimaryKeyRelatedField(
        source="building",
        queryset=Building.objects.none(),
        required=False,
        allow_null=True,
    )
    property_id = serializers.PrimaryKeyRelatedField(
        source="property",
        queryset=Property.objects.none(),
        required=False,
        allow_null=True,
    )
    tenant_ids = serializers.PrimaryKeyRelatedField(
        source="target_tenants",
        queryset=Tenant.objects.none(),
        many=True,
        required=False,
    )
    estate_name = serializers.CharField(source="estate.name", read_only=True, allow_null=True)
    building_name = serializers.CharField(
        source="building.name",
        read_only=True,
        allow_null=True,
    )
    property_name = serializers.CharField(
        source="property.property_name",
        read_only=True,
        allow_null=True,
    )
    targeted_tenants = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = [
            "id",
            "organization_id",
            "title",
            "body",
            "announcement_type",
            "announcement_type_display",
            "audience_type",
            "audience_type_display",
            "estate_id",
            "estate_name",
            "building_id",
            "building_name",
            "property_id",
            "property_name",
            "tenant_ids",
            "targeted_tenants",
            "status",
            "status_display",
            "scheduled_at",
            "published_at",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "announcement_type_display",
            "audience_type_display",
            "targeted_tenants",
            "status",
            "status_display",
            "scheduled_at",
            "published_at",
            "created_by",
            "created_at",
            "updated_at",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organization = self.context.get("active_organization")
        if not organization:
            return

        today = timezone.localdate()
        self.fields["estate_id"].queryset = Estate.objects.filter(
            organization=organization,
            is_deleted=False,
        )
        self.fields["building_id"].queryset = Building.objects.filter(
            estate__organization=organization,
            estate__is_deleted=False,
            is_deleted=False,
        )
        self.fields["property_id"].queryset = Property.objects.filter(
            organization=organization,
            is_deleted=False,
        )
        self.fields["tenant_ids"].child_relation.queryset = Tenant.objects.filter(
            organization=organization,
            status=TenantStatus.ACTIVE,
            is_deleted=False,
            tenancies__organization=organization,
            tenancies__status=TenancyStatus.ACTIVE,
            tenancies__is_deleted=False,
            tenancies__start_date__lte=today,
            tenancies__property__is_deleted=False,
        ).filter(
            Q(tenancies__end_date__isnull=True)
            | Q(tenancies__end_date__gte=today)
        ).distinct()

    def get_targeted_tenants(self, obj):
        return [
            {
                "id": str(tenant.id),
                "name": f"{tenant.first_name} {tenant.last_name}".strip(),
            }
            for tenant in obj.target_tenants.all()
        ]

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Announcement title cannot be blank.")
        return value

    def validate_body(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Announcement content cannot be blank.")
        return value

    def validate(self, attrs):
        audience_type = attrs.get(
            "audience_type",
            self.instance.audience_type if self.instance else AnnouncementAudienceType.ALL_RESIDENTS,
        )
        targets = {
            "estate": attrs.get("estate", self.instance.estate if self.instance else None),
            "building": attrs.get(
                "building",
                self.instance.building if self.instance else None,
            ),
            "property": attrs.get(
                "property",
                self.instance.property if self.instance else None,
            ),
        }
        target_tenants = attrs.get(
            "target_tenants",
            list(self.instance.target_tenants.all()) if self.instance else [],
        )
        required_target = {
            AnnouncementAudienceType.ALL_RESIDENTS: None,
            AnnouncementAudienceType.ESTATE: "estate",
            AnnouncementAudienceType.BUILDING: "building",
            AnnouncementAudienceType.PROPERTY: "property",
            AnnouncementAudienceType.SELECTED_TENANTS: "target_tenants",
        }.get(audience_type)

        for field, target in targets.items():
            if (field == required_target and target is None) or (
                field != required_target and target is not None
            ):
                raise serializers.ValidationError(
                    {field: "Provide only the target required by the selected audience."}
                )
        if required_target == "target_tenants" and not target_tenants:
            raise serializers.ValidationError(
                {"tenant_ids": "Select at least one current resident."}
            )
        if required_target != "target_tenants" and target_tenants:
            raise serializers.ValidationError(
                {"tenant_ids": "Tenant targets are only valid for selected-tenant audiences."}
            )
        building = targets["building"]
        estate = targets["estate"]
        if building and estate and building.estate_id != estate.id:
            raise serializers.ValidationError(
                {"building_id": "Building must belong to the selected estate."}
            )
        return attrs


class PublishAnnouncementSerializer(serializers.Serializer):
    scheduled_at = serializers.DateTimeField(required=False, allow_null=True)

    def validate_scheduled_at(self, value):
        if value is not None and value <= timezone.now():
            raise serializers.ValidationError(
                "Choose a future publication time or leave this blank to publish now."
            )
        return value
