import os

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.urls import reverse
from rest_framework import serializers
from apps.organizations.roles import MembershipStatus
from apps.properties.models import Property, PropertyUnit
from apps.tenants.models import Tenant
from . import services
from .file_validation import validate_tenancy_document
from .models import Tenancy, TenancyDocument, TenancyEvent


User = get_user_model()


class TenancySerializer(serializers.ModelSerializer):
    """Serializer for the organization-scoped Tenancy CRUD API.

    Related querysets (property, unit, tenant) are scoped to the active
    organization so a request can never reference another organization's
    records. Field-level and cross-field validation is delegated to the
    model's ``clean()`` method to keep a single source of truth.
    """

    organization_id = serializers.UUIDField(source="organization.id", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    property_reference = serializers.CharField(
        source="property.property_reference", read_only=True
    )
    property_name = serializers.CharField(
        source="property.property_name", read_only=True
    )
    property_unit_reference = serializers.CharField(
        source="property_unit.unit_reference", read_only=True, allow_null=True
    )
    property_unit_name = serializers.CharField(
        source="property_unit.unit_name", read_only=True, allow_null=True
    )
    tenant_reference = serializers.CharField(
        source="tenant.tenant_reference", read_only=True
    )
    tenant_name = serializers.SerializerMethodField()
    created_by_email = serializers.EmailField(
        source="created_by.email", read_only=True, allow_null=True
    )
    available_transitions = serializers.SerializerMethodField()
    agreement_document = serializers.SerializerMethodField()
    agreement_document_upload = serializers.FileField(
        source="agreement_document",
        required=False,
        allow_null=True,
        write_only=True,
    )

    class Meta:
        model = Tenancy
        fields = [
            "id",
            "organization_id",
            "organization_name",
            "property",
            "property_reference",
            "property_name",
            "property_unit",
            "property_unit_reference",
            "property_unit_name",
            "tenant",
            "tenant_reference",
            "tenant_name",
            "agreement_reference",
            "tenancy_type",
            "start_date",
            "end_date",
            "rent_amount",
            "currency",
            "payment_frequency",
            "payment_due_day",
            "security_deposit",
            "status",
            "allow_shared_occupancy",
            "agreement_document",
            "agreement_document_upload",
            "notes",
            "termination_date",
            "termination_reason",
            "available_transitions",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "organization_name",
            "property_reference",
            "property_name",
            "property_unit_reference",
            "property_unit_name",
            "tenant_reference",
            "tenant_name",
            "created_by_email",
            "agreement_document",
            "termination_date",
            "termination_reason",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "agreement_reference": {"trim_whitespace": True},
            "currency": {"required": False},
            "tenancy_type": {"required": False},
            "payment_frequency": {"required": False},
            "payment_due_day": {"required": False, "min_value": 1, "max_value": 31},
            "security_deposit": {"required": False, "min_value": 0},
            "rent_amount": {"min_value": 0},
            "status": {"required": False},
            "allow_shared_occupancy": {"required": False, "default": False},
            "notes": {"required": False, "allow_blank": True},
            "termination_date": {"required": False, "allow_null": True},
            "termination_reason": {"required": False, "allow_blank": True},
            "property_unit": {"required": False, "allow_null": True},
            "end_date": {"required": False, "allow_null": True},
            "created_by": {"required": False, "allow_null": True},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if organization:
            fields["property"].queryset = Property.objects.filter(
                organization=organization,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            )
            fields["property_unit"].queryset = PropertyUnit.objects.filter(
                property__organization=organization,
                property__is_deleted=False,
                property__organization__is_active=True,
                property__organization__is_deleted=False,
            )
            fields["tenant"].queryset = Tenant.objects.filter(
                organization=organization,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            )
            fields["created_by"].queryset = User.objects.filter(
                is_active=True,
                memberships__organization=organization,
                memberships__status=MembershipStatus.ACTIVE,
                memberships__is_deleted=False,
            ).distinct()
        else:
            fields["property"].queryset = Property.objects.none()
            fields["property_unit"].queryset = PropertyUnit.objects.none()
            fields["tenant"].queryset = Tenant.objects.none()
            fields["created_by"].queryset = User.objects.none()
        # Status is set at creation (default DRAFT) and advanced only through
        # the lifecycle transition endpoints, never via direct PATCH/PUT.
        if self.instance is not None:
            fields["status"].read_only = True
        return fields

    def get_tenant_name(self, obj):
        return f"{obj.tenant.first_name} {obj.tenant.last_name}".strip()

    def get_available_transitions(self, obj):
        return services.get_allowed_transitions(obj)

    def get_agreement_document(self, obj):
        if not obj.agreement_document:
            return None
        path = reverse("tenancy-agreement-document", kwargs={"pk": obj.pk})
        request = self.context.get("request")
        return request.build_absolute_uri(path) if request else path

    def validate_agreement_reference(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("Agreement reference cannot be blank.")
        organization = self.context.get("active_organization")
        if organization:
            tenancies = Tenancy.objects.filter(
                organization=organization,
                agreement_reference__iexact=value,
            )
            if self.instance:
                tenancies = tenancies.exclude(pk=self.instance.pk)
            if tenancies.exists():
                raise serializers.ValidationError(
                    "A tenancy with this agreement reference already exists in this organization."
                )
        return value

    def validate(self, attrs):
        organization = self.context.get("active_organization")
        if not organization:
            raise serializers.ValidationError(
                "An active organization membership is required to manage tenancies."
            )

        property_record = attrs.get(
            "property", self.instance.property if self.instance else None
        )
        property_unit = attrs.get(
            "property_unit", self.instance.property_unit if self.instance else None
        )
        tenant = attrs.get("tenant", self.instance.tenant if self.instance else None)

        if not self.instance and not property_record:
            raise serializers.ValidationError({"property": "This field is required."})
        if not self.instance and not tenant:
            raise serializers.ValidationError({"tenant": "This field is required."})

        # Org-scoped guards before delegating to the model.
        if property_record and property_record.organization_id != organization.id:
            raise serializers.ValidationError(
                {"property": "Property must belong to the active organization."}
            )
        if tenant and tenant.organization_id != organization.id:
            raise serializers.ValidationError(
                {"tenant": "Tenant must belong to the active organization."}
            )
        if (
            property_unit
            and property_record
            and property_unit.property_id != property_record.id
        ):
            raise serializers.ValidationError(
                {"property_unit": "The unit must belong to the selected property."}
            )

        candidate = Tenancy(
            organization=organization,
            property=property_record,
            property_unit=property_unit,
            tenant=tenant,
            agreement_reference=attrs.get(
                "agreement_reference",
                self.instance.agreement_reference if self.instance else "",
            ),
            tenancy_type=attrs.get(
                "tenancy_type",
                self.instance.tenancy_type if self.instance else "RESIDENTIAL",
            ),
            start_date=attrs.get(
                "start_date", self.instance.start_date if self.instance else None
            ),
            end_date=attrs.get(
                "end_date", self.instance.end_date if self.instance else None
            ),
            rent_amount=attrs.get(
                "rent_amount", self.instance.rent_amount if self.instance else None
            ),
            currency=attrs.get(
                "currency", self.instance.currency if self.instance else "GHS"
            ),
            payment_frequency=attrs.get(
                "payment_frequency",
                self.instance.payment_frequency if self.instance else "MONTHLY",
            ),
            payment_due_day=attrs.get(
                "payment_due_day",
                self.instance.payment_due_day if self.instance else 1,
            ),
            security_deposit=attrs.get(
                "security_deposit",
                self.instance.security_deposit if self.instance else 0,
            ),
            status=attrs.get(
                "status", self.instance.status if self.instance else "DRAFT"
            ),
            allow_shared_occupancy=attrs.get(
                "allow_shared_occupancy",
                self.instance.allow_shared_occupancy if self.instance else False,
            ),
            notes=attrs.get("notes", self.instance.notes if self.instance else ""),
            termination_date=attrs.get(
                "termination_date",
                self.instance.termination_date if self.instance else None,
            ),
            termination_reason=attrs.get(
                "termination_reason",
                self.instance.termination_reason if self.instance else "",
            ),
            created_by=attrs.get(
                "created_by", self.instance.created_by if self.instance else None
            ),
        )
        if self.instance:
            candidate.pk = self.instance.pk
            candidate.agreement_document = self.instance.agreement_document
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return attrs


class TenancyEventSerializer(serializers.ModelSerializer):
    """Read-only serializer for the immutable tenancy event/audit log."""

    event_type_display = serializers.CharField(
        source="get_event_type_display", read_only=True
    )
    from_status_display = serializers.CharField(
        source="get_from_status_display", read_only=True, allow_null=True
    )
    to_status_display = serializers.CharField(
        source="get_to_status_display", read_only=True, allow_null=True
    )
    actor_email = serializers.EmailField(
        source="actor.email", read_only=True, allow_null=True
    )

    class Meta:
        model = TenancyEvent
        fields = [
            "id",
            "event_type",
            "event_type_display",
            "from_status",
            "from_status_display",
            "to_status",
            "to_status_display",
            "description",
            "changes",
            "actor_email",
            "created_at",
        ]
        read_only_fields = fields


class TenancyDocumentSerializer(serializers.ModelSerializer):
    """Serializer for private tenancy document uploads (P1-LEASE-05)."""

    organization_id = serializers.UUIDField(source="organization.id", read_only=True)
    tenancy_reference = serializers.CharField(
        source="tenancy.agreement_reference", read_only=True
    )
    document_type_display = serializers.CharField(
        source="get_document_type_display", read_only=True
    )
    download_url = serializers.SerializerMethodField()
    file = serializers.FileField(write_only=True, required=False)
    original_filename = serializers.CharField(read_only=True)
    uploaded_by_email = serializers.EmailField(
        source="uploaded_by.email", read_only=True, allow_null=True
    )

    class Meta:
        model = TenancyDocument
        fields = [
            "id",
            "organization_id",
            "tenancy",
            "tenancy_reference",
            "document_type",
            "document_type_display",
            "file",
            "original_filename",
            "description",
            "uploaded_by_email",
            "download_url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "tenancy_reference",
            "document_type_display",
            "original_filename",
            "uploaded_by_email",
            "download_url",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "description": {"required": False, "allow_blank": True},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if organization:
            fields["tenancy"].queryset = Tenancy.objects.filter(
                organization=organization,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            )
        else:
            fields["tenancy"].queryset = Tenancy.objects.none()
        return fields

    def get_download_url(self, obj):
        request = self.context.get("request")
        path = f"/api/v1/tenancy-documents/{obj.pk}/download/"
        return request.build_absolute_uri(path) if request else path

    def validate(self, attrs):
        uploaded_file = attrs.get("file")
        if uploaded_file:
            validate_tenancy_document(uploaded_file)
        elif self.instance is None:
            raise serializers.ValidationError({"file": "A file is required."})
        if self.instance is None and not attrs.get("document_type"):
            raise serializers.ValidationError({"document_type": "This field is required."})
        if self.instance is None and not attrs.get("tenancy"):
            raise serializers.ValidationError({"tenancy": "This field is required."})
        return attrs

    def create(self, validated_data):
        validated_data["original_filename"] = self.get_original_filename(
            validated_data["file"]
        )
        return super().create(validated_data)

    def update(self, instance, validated_data):
        uploaded_file = validated_data.get("file")
        if uploaded_file:
            validated_data["original_filename"] = self.get_original_filename(uploaded_file)
        return super().update(instance, validated_data)

    @staticmethod
    def get_original_filename(uploaded_file):
        return os.path.basename(uploaded_file.name.replace("\\", "/"))[:255]
