from rest_framework import serializers
from django.core.exceptions import ValidationError as DjangoValidationError
from apps.organizations.models import Organization
from apps.organizations.roles import MembershipRole
from apps.properties.models import Property, PropertyUnit
from .models import (
    PropertyManagementAssignment,
    PropertyManagementFeeType,
    PropertyManagementStatus,
    PropertyOwner,
    PropertyOwnership,
)


class PropertyOwnerSerializer(serializers.ModelSerializer):
    managing_organization_id = serializers.UUIDField(
        read_only=True,
    )
    managing_organization_name = serializers.CharField(
        source="managing_organization.name",
        read_only=True,
    )
    organization_name = serializers.CharField(
        source="organization.name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = PropertyOwner
        fields = [
            "id",
            "managing_organization_id",
            "managing_organization_name",
            "organization",
            "organization_name",
            "owner_type",
            "full_name_or_company_name",
            "email",
            "phone",
            "address",
            "identification_reference",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "managing_organization_id",
            "managing_organization_name",
            "organization_name",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "full_name_or_company_name": {"trim_whitespace": True},
            "email": {"allow_blank": True, "required": False},
            "phone": {"allow_blank": True, "required": False},
            "address": {"required": False, "allow_blank": True},
            "identification_reference": {"required": False, "allow_blank": True},
            "notes": {"required": False, "allow_blank": True},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if organization:
            fields["organization"].queryset = Organization.objects.filter(
                pk=organization.pk,
                is_active=True,
                is_deleted=False,
            )
        else:
            fields["organization"].queryset = Organization.objects.none()

        request = self.context.get("request")
        if request and not request.user.is_superuser:
            membership = self.context.get("membership")
            if not membership or membership.role not in {
                MembershipRole.ORG_ADMIN,
                MembershipRole.PROPERTY_MANAGER,
            }:
                fields.pop("identification_reference", None)
        return fields

    def validate_full_name_or_company_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Owner name cannot be blank.")
        return value


class PropertyOwnershipSerializer(serializers.ModelSerializer):
    property_reference = serializers.CharField(
        source="property.property_reference",
        read_only=True,
    )
    property_name = serializers.CharField(
        source="property.property_name",
        read_only=True,
    )
    property_unit_reference = serializers.CharField(
        source="property_unit.unit_reference",
        read_only=True,
        allow_null=True,
    )
    property_unit_name = serializers.CharField(
        source="property_unit.unit_name",
        read_only=True,
        allow_null=True,
    )
    owner_name = serializers.CharField(
        source="owner.full_name_or_company_name",
        read_only=True,
    )
    owner_type = serializers.CharField(source="owner.owner_type", read_only=True)
    organization_id = serializers.UUIDField(
        source="property.organization_id",
        read_only=True,
    )

    class Meta:
        model = PropertyOwnership
        fields = [
            "id",
            "organization_id",
            "property",
            "property_reference",
            "property_name",
            "property_unit",
            "property_unit_reference",
            "property_unit_name",
            "owner",
            "owner_name",
            "owner_type",
            "ownership_percentage",
            "ownership_start_date",
            "ownership_end_date",
            "is_primary_owner",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "property_reference",
            "property_name",
            "property_unit_reference",
            "property_unit_name",
            "owner_name",
            "owner_type",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "ownership_percentage": {
                "required": False,
                "allow_null": True,
                "min_value": 0,
                "max_value": 100,
            },
            "ownership_end_date": {"required": False, "allow_null": True},
            "property_unit": {"required": False, "allow_null": True},
            "is_primary_owner": {"required": False},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if organization:
            property_queryset = Property.objects.filter(
                organization=organization,
                organization__is_active=True,
                organization__is_deleted=False,
            )
            unit_queryset = PropertyUnit.objects.filter(
                property__organization=organization,
                property__is_deleted=False,
                property__organization__is_active=True,
                property__organization__is_deleted=False,
            )
            owner_queryset = PropertyOwner.objects.filter(
                managing_organization=organization,
                managing_organization__is_active=True,
                managing_organization__is_deleted=False,
            )
        else:
            property_queryset = Property.objects.none()
            unit_queryset = PropertyUnit.objects.none()
            owner_queryset = PropertyOwner.objects.none()
        fields["property"].queryset = property_queryset
        fields["property_unit"].queryset = unit_queryset
        fields["owner"].queryset = owner_queryset
        return fields

    def validate(self, attrs):
        property_record = attrs.get(
            "property",
            self.instance.property if self.instance else None,
        )
        owner = attrs.get("owner", self.instance.owner if self.instance else None)
        property_unit = attrs.get(
            "property_unit",
            self.instance.property_unit if self.instance else None,
        )
        start_date = attrs.get(
            "ownership_start_date",
            self.instance.ownership_start_date if self.instance else None,
        )
        end_date = attrs.get(
            "ownership_end_date",
            self.instance.ownership_end_date if self.instance else None,
        )
        percentage = attrs.get(
            "ownership_percentage",
            self.instance.ownership_percentage if self.instance else None,
        )

        if not self.instance and not property_record:
            raise serializers.ValidationError({"property": "This field is required."})
        if not self.instance and not owner:
            raise serializers.ValidationError({"owner": "This field is required."})
        if not self.instance and not start_date:
            raise serializers.ValidationError({
                "ownership_start_date": "This field is required."
            })

        if property_record and owner:
            if owner.managing_organization_id != property_record.organization_id:
                raise serializers.ValidationError({
                    "owner": "Owner and property must belong to the active organization."
                })
        if property_unit and property_record and property_unit.property_id != property_record.id:
            raise serializers.ValidationError({
                "property_unit": "The unit must belong to the selected property."
            })
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError({
                "ownership_end_date": "End date cannot be before start date."
            })

        candidate = PropertyOwnership(
            property=property_record,
            property_unit=property_unit,
            owner=owner,
            ownership_start_date=start_date,
            ownership_end_date=end_date,
            ownership_percentage=percentage,
            is_primary_owner=attrs.get(
                "is_primary_owner",
                self.instance.is_primary_owner if self.instance else False,
            ),
        )
        if self.instance:
            candidate.pk = self.instance.pk
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return attrs


class PropertyManagementAssignmentSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(
        source="managing_organization_id",
        read_only=True,
    )
    organization_name = serializers.CharField(
        source="managing_organization.name",
        read_only=True,
    )
    property_reference = serializers.CharField(
        source="property.property_reference",
        read_only=True,
    )
    property_name = serializers.CharField(
        source="property.property_name",
        read_only=True,
    )
    property_organization_id = serializers.UUIDField(
        source="property.organization_id",
        read_only=True,
    )
    property_unit_reference = serializers.CharField(
        source="property_unit.unit_reference",
        read_only=True,
        allow_null=True,
    )
    property_unit_name = serializers.CharField(
        source="property_unit.unit_name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = PropertyManagementAssignment
        fields = [
            "id",
            "organization_id",
            "organization_name",
            "property",
            "property_reference",
            "property_name",
            "property_organization_id",
            "property_unit",
            "property_unit_reference",
            "property_unit_name",
            "management_start_date",
            "management_end_date",
            "management_fee_type",
            "management_fee_value",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "organization_name",
            "property_reference",
            "property_name",
            "property_organization_id",
            "property_unit_reference",
            "property_unit_name",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "property_unit": {"required": False, "allow_null": True},
            "management_end_date": {"required": False, "allow_null": True},
            "management_fee_type": {"required": False},
            "status": {"required": False},
        }

    def get_fields(self):
        fields = super().get_fields()
        fields["property"].queryset = Property.objects.filter(
            is_deleted=False,
            organization__is_active=True,
            organization__is_deleted=False,
        )
        fields["property_unit"].queryset = PropertyUnit.objects.filter(
            is_deleted=False,
            property__is_deleted=False,
            property__organization__is_active=True,
            property__organization__is_deleted=False,
        )
        return fields

    def validate(self, attrs):
        property_record = attrs.get(
            "property",
            self.instance.property if self.instance else None,
        )
        property_unit = attrs.get(
            "property_unit",
            self.instance.property_unit if self.instance else None,
        )
        start_date = attrs.get(
            "management_start_date",
            self.instance.management_start_date if self.instance else None,
        )
        end_date = attrs.get(
            "management_end_date",
            self.instance.management_end_date if self.instance else None,
        )
        fee_type = attrs.get(
            "management_fee_type",
            self.instance.management_fee_type
            if self.instance
            else PropertyManagementFeeType.PERCENTAGE,
        )
        fee_value = attrs.get(
            "management_fee_value",
            self.instance.management_fee_value if self.instance else None,
        )
        organization = self.context.get("active_organization")

        if not self.instance and not property_record:
            raise serializers.ValidationError({"property": "This field is required."})
        if not self.instance and not start_date:
            raise serializers.ValidationError({
                "management_start_date": "This field is required."
            })
        if not organization:
            raise serializers.ValidationError(
                {"managing_organization": "An active managing organization is required."}
            )
        if property_unit and property_record and property_unit.property_id != property_record.id:
            raise serializers.ValidationError({
                "property_unit": "The unit must belong to the selected property."
            })

        candidate = PropertyManagementAssignment(
            property=property_record,
            property_unit=property_unit,
            managing_organization=organization,
            management_start_date=start_date,
            management_end_date=end_date,
            management_fee_type=fee_type,
            management_fee_value=fee_value,
            status=attrs.get(
                "status",
                self.instance.status if self.instance else PropertyManagementStatus.ACTIVE,
            ),
        )
        if self.instance:
            candidate.pk = self.instance.pk
            candidate.managing_organization_id = self.instance.managing_organization_id
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return attrs
