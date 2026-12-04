from rest_framework import serializers
from .models import Building, Estate, Property, PropertyUnit


class EstateSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(source="organization.id", read_only=True)
    cover_image_url = serializers.SerializerMethodField()

    class Meta:
        model = Estate
        fields = [
            "id",
            "organization_id",
            "name",
            "reference_code",
            "description",
            "location",
            "region",
            "city",
            "country",
            "estate_type",
            "status",
            "cover_image",
            "cover_image_url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization_id", "created_at", "updated_at"]
        extra_kwargs = {
            "cover_image": {"required": False, "allow_null": True, "write_only": True},
            "reference_code": {"trim_whitespace": True},
        }

    def get_cover_image_url(self, obj):
        if not obj.cover_image:
            return None
        request = self.context.get("request")
        if request:
            return request.build_absolute_uri(obj.cover_image.url)
        return obj.cover_image.url

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Estate name cannot be blank.")
        return value

    def validate_reference_code(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("Reference code cannot be blank.")
        organization = self.context.get("organization")
        if organization:
            estates = Estate.objects.filter(
                organization=organization,
                reference_code__iexact=value,
            )
            if self.instance:
                estates = estates.exclude(pk=self.instance.pk)
            if estates.exists():
                raise serializers.ValidationError(
                    "An estate with this reference code already exists in this organization."
                )
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get("reference_code"):
            raise serializers.ValidationError(
                {"reference_code": "This field is required."}
            )
        return attrs


class BuildingSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(
        source="estate.organization_id",
        read_only=True,
    )
    estate_name = serializers.CharField(source="estate.name", read_only=True)

    class Meta:
        model = Building
        fields = [
            "id",
            "organization_id",
            "estate",
            "estate_name",
            "name",
            "building_code",
            "description",
            "building_type",
            "address",
            "number_of_floors",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization_id", "estate_name", "created_at", "updated_at"]
        extra_kwargs = {
            "building_code": {"trim_whitespace": True},
            "number_of_floors": {"min_value": 1},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("organization")
        estate_queryset = Estate.objects.all()
        if organization:
            estate_queryset = estate_queryset.filter(organization=organization)
        else:
            estate_queryset = estate_queryset.none()
        fields["estate"].queryset = estate_queryset
        return fields

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Building name cannot be blank.")
        return value

    def validate_building_code(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("Building code cannot be blank.")
        return value

    def validate(self, attrs):
        estate = attrs.get("estate") or (self.instance.estate if self.instance else None)
        building_code = attrs.get("building_code") or (
            self.instance.building_code if self.instance else ""
        )
        if estate and building_code:
            buildings = Building.objects.filter(
                estate=estate,
                building_code__iexact=building_code.strip(),
            )
            if self.instance:
                buildings = buildings.exclude(pk=self.instance.pk)
            if buildings.exists():
                raise serializers.ValidationError({
                    "building_code": "A building with this code already exists in this estate."
                })
        return attrs


class PropertySerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(source="organization.id", read_only=True)
    estate_name = serializers.CharField(source="estate.name", read_only=True, allow_null=True)
    building_name = serializers.CharField(source="building.name", read_only=True, allow_null=True)

    class Meta:
        model = Property
        fields = [
            "id",
            "organization_id",
            "estate",
            "estate_name",
            "building",
            "building_name",
            "property_reference",
            "property_name",
            "property_type",
            "description",
            "address",
            "region",
            "city",
            "country",
            "bedrooms",
            "bathrooms",
            "floor_area",
            "plot_size",
            "status",
            "listing_status",
            "occupancy_status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "estate_name",
            "building_name",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "property_reference": {"trim_whitespace": True},
            "property_name": {"trim_whitespace": True},
            "bedrooms": {"min_value": 0},
            "bathrooms": {"min_value": 0},
            "floor_area": {"min_value": 0, "required": False, "allow_null": True},
            "plot_size": {"min_value": 0, "required": False, "allow_null": True},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("organization")
        if organization:
            estate_queryset = Estate.objects.filter(organization=organization)
            building_queryset = Building.objects.filter(
                estate__organization=organization,
                estate__is_deleted=False,
                estate__organization__is_active=True,
                estate__organization__is_deleted=False,
            )
        else:
            estate_queryset = Estate.objects.none()
            building_queryset = Building.objects.none()
        fields["estate"].queryset = estate_queryset
        fields["building"].queryset = building_queryset
        return fields

    def validate_property_reference(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("Property reference cannot be blank.")
        organization = self.context.get("organization")
        if organization:
            properties = Property.objects.filter(
                organization=organization,
                property_reference__iexact=value,
            )
            if self.instance:
                properties = properties.exclude(pk=self.instance.pk)
            if properties.exists():
                raise serializers.ValidationError(
                    "A property with this reference already exists in this organization."
                )
        return value

    def validate_property_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Property name cannot be blank.")
        return value

    def validate(self, attrs):
        estate = attrs.get("estate", self.instance.estate if self.instance else None)
        building = attrs.get("building", self.instance.building if self.instance else None)
        if building and estate and building.estate_id != estate.id:
            raise serializers.ValidationError({
                "building": "Building must belong to the selected estate."
            })
        if self.instance is None and not attrs.get("property_reference"):
            raise serializers.ValidationError({
                "property_reference": "This field is required."
            })
        return attrs


class PropertyUnitSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(
        source="property.organization_id",
        read_only=True,
    )
    property_name = serializers.CharField(source="property.property_name", read_only=True)
    property_reference = serializers.CharField(
        source="property.property_reference",
        read_only=True,
    )

    class Meta:
        model = PropertyUnit
        fields = [
            "id",
            "organization_id",
            "property",
            "property_name",
            "property_reference",
            "unit_reference",
            "unit_name",
            "unit_type",
            "bedrooms",
            "bathrooms",
            "floor",
            "size",
            "occupancy_status",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "property_name",
            "property_reference",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "unit_reference": {"trim_whitespace": True},
            "unit_name": {"trim_whitespace": True},
            "bedrooms": {"min_value": 0},
            "bathrooms": {"min_value": 0},
            "size": {"min_value": 0, "required": False, "allow_null": True},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("organization")
        if organization:
            property_queryset = Property.objects.filter(
                organization=organization,
                organization__is_active=True,
                organization__is_deleted=False,
            )
        else:
            property_queryset = Property.objects.none()
        fields["property"].queryset = property_queryset
        return fields

    def validate_unit_reference(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("Unit reference cannot be blank.")
        return value

    def validate_unit_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Unit name cannot be blank.")
        return value

    def validate(self, attrs):
        property_record = attrs.get("property", self.instance.property if self.instance else None)
        unit_reference = attrs.get(
            "unit_reference",
            self.instance.unit_reference if self.instance else "",
        )
        if property_record and unit_reference:
            units = PropertyUnit.objects.filter(
                property=property_record,
                unit_reference__iexact=unit_reference.strip(),
            )
            if self.instance:
                units = units.exclude(pk=self.instance.pk)
            if units.exists():
                raise serializers.ValidationError({
                    "unit_reference": "A unit with this reference already exists in this property."
                })
        if self.instance is None and not attrs.get("unit_reference"):
            raise serializers.ValidationError({
                "unit_reference": "This field is required."
            })
        return attrs
