import os
from rest_framework import serializers
from .file_validation import validate_property_file
from .models import Property, PropertyFile


class PropertyFileSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(
        source="property.organization_id",
        read_only=True,
    )
    property_name = serializers.CharField(source="property.property_name", read_only=True)
    download_url = serializers.SerializerMethodField()
    file = serializers.FileField(write_only=True, required=False)
    original_filename = serializers.CharField(read_only=True)

    class Meta:
        model = PropertyFile
        fields = [
            "id",
            "organization_id",
            "property",
            "property_name",
            "file_type",
            "file",
            "original_filename",
            "description",
            "download_url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "property_name",
            "original_filename",
            "download_url",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "description": {"required": False, "allow_blank": True},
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

    def get_download_url(self, obj):
        request = self.context.get("request")
        path = f"/api/v1/property-files/{obj.pk}/download/"
        return request.build_absolute_uri(path) if request else path

    def validate(self, attrs):
        file_type = attrs.get(
            "file_type",
            self.instance.file_type if self.instance else None,
        )
        uploaded_file = attrs.get("file")
        if uploaded_file:
            if not file_type:
                raise serializers.ValidationError({
                    "file_type": "This field is required when uploading a file."
                })
            validate_property_file(uploaded_file, file_type)
        elif self.instance is None:
            raise serializers.ValidationError({"file": "A file is required."})
        elif file_type != self.instance.file_type:
            raise serializers.ValidationError({
                "file": "Upload a replacement file when changing its type."
            })

        if self.instance is None and not attrs.get("file_type"):
            raise serializers.ValidationError({"file_type": "This field is required."})
        return attrs

    def create(self, validated_data):
        uploaded_file = validated_data["file"]
        validated_data["original_filename"] = self.get_original_filename(uploaded_file)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        uploaded_file = validated_data.get("file")
        if uploaded_file:
            validated_data["original_filename"] = self.get_original_filename(uploaded_file)
        return super().update(instance, validated_data)

    @staticmethod
    def get_original_filename(uploaded_file):
        return os.path.basename(uploaded_file.name.replace("\\", "/"))[:255]
