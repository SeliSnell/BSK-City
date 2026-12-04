from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.urls import reverse
from rest_framework import serializers
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.tenancies.models import Tenancy
from .models import Occupant, Tenant


User = get_user_model()


class TenantSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(source="organization.id", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True, allow_null=True)
    account_status = serializers.SerializerMethodField()
    profile_photo = serializers.SerializerMethodField()
    profile_photo_upload = serializers.ImageField(
        source="profile_photo",
        required=False,
        allow_null=True,
        write_only=True,
    )

    class Meta:
        model = Tenant
        fields = [
            "id",
            "organization_id",
            "organization_name",
            "user",
            "user_email",
            "account_status",
            "tenant_reference",
            "first_name",
            "last_name",
            "email",
            "phone",
            "alternative_phone",
            "emergency_contact_name",
            "emergency_contact_phone",
            "address",
            "profile_photo",
            "profile_photo_upload",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "organization_name",
            "user_email",
            "account_status",
            "profile_photo",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "user": {"required": False, "allow_null": True},
            "tenant_reference": {"trim_whitespace": True},
            "email": {"required": False, "allow_blank": True},
            "phone": {"required": False, "allow_blank": True},
            "alternative_phone": {"required": False, "allow_blank": True},
            "emergency_contact_name": {"required": False, "allow_blank": True},
            "emergency_contact_phone": {"required": False, "allow_blank": True},
            "address": {"required": False, "allow_blank": True},
            "status": {"required": False},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if organization:
            fields["user"].queryset = User.objects.filter(
                is_active=True,
                memberships__organization=organization,
                memberships__status=MembershipStatus.ACTIVE,
                memberships__is_deleted=False,
            ).distinct()
        else:
            fields["user"].queryset = User.objects.none()
        return fields

    def get_profile_photo(self, obj):
        if not obj.profile_photo:
            return None
        path = reverse("tenant-photo", kwargs={"pk": obj.pk})
        request = self.context.get("request")
        return request.build_absolute_uri(path) if request else path

    def get_account_status(self, obj):
        if not obj.user_id:
            return "NOT_INVITED"

        memberships = getattr(obj.user, "tenant_memberships", None)
        if memberships is None:
            memberships = obj.user.memberships.filter(
                organization_id=obj.organization_id,
                role=MembershipRole.TENANT,
                is_deleted=False,
            )
        membership = next(
            (item for item in memberships if item.organization_id == obj.organization_id),
            None,
        )
        if (
            membership
            and membership.status == MembershipStatus.PENDING
            and not obj.user.is_active
        ):
            return "INVITED"
        if (
            membership
            and membership.status == MembershipStatus.ACTIVE
            and obj.user.is_active
        ):
            return "ACTIVE"
        return "LINKED"

    def validate_tenant_reference(self, value):
        value = value.strip().upper()
        organization = self.context.get("active_organization")
        tenants = Tenant.objects.filter(
            organization=organization,
            tenant_reference__iexact=value,
        )
        if self.instance:
            tenants = tenants.exclude(pk=self.instance.pk)
        if tenants.exists():
            raise serializers.ValidationError(
                "A tenant with this reference already exists in this organization."
            )
        return value

    def validate(self, attrs):
        linked_user = attrs.get("user", self.instance.user if self.instance else None)
        if (
            self.instance
            and linked_user
            and "email" in attrs
            and attrs["email"].strip().casefold() != linked_user.email.casefold()
        ):
            raise serializers.ValidationError(
                {"email": "A linked account's email address cannot be changed here."}
            )

        values = {
            "organization": self.context.get("active_organization"),
            "user": attrs.get("user", self.instance.user if self.instance else None),
            "tenant_reference": attrs.get(
                "tenant_reference",
                self.instance.tenant_reference if self.instance else "",
            ),
            "first_name": attrs.get(
                "first_name",
                self.instance.first_name if self.instance else "",
            ),
            "last_name": attrs.get(
                "last_name",
                self.instance.last_name if self.instance else "",
            ),
            "email": attrs.get("email", self.instance.email if self.instance else ""),
            "phone": attrs.get("phone", self.instance.phone if self.instance else ""),
            "alternative_phone": attrs.get(
                "alternative_phone",
                self.instance.alternative_phone if self.instance else "",
            ),
            "emergency_contact_name": attrs.get(
                "emergency_contact_name",
                self.instance.emergency_contact_name if self.instance else "",
            ),
            "emergency_contact_phone": attrs.get(
                "emergency_contact_phone",
                self.instance.emergency_contact_phone if self.instance else "",
            ),
            "address": attrs.get("address", self.instance.address if self.instance else ""),
            "status": attrs.get("status", self.instance.status if self.instance else "ACTIVE"),
        }
        candidate = Tenant(**values)
        if self.instance:
            candidate.pk = self.instance.pk
            candidate.profile_photo = self.instance.profile_photo
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return attrs


class OccupantSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(
        source="tenancy.organization_id",
        read_only=True,
    )
    tenant_id = serializers.UUIDField(source="tenancy.tenant_id", read_only=True)
    tenant_name = serializers.SerializerMethodField()
    agreement_reference = serializers.CharField(
        source="tenancy.agreement_reference",
        read_only=True,
    )
    property_id = serializers.UUIDField(source="tenancy.property_id", read_only=True)
    property_name = serializers.CharField(
        source="tenancy.property.property_name",
        read_only=True,
    )
    property_unit_id = serializers.UUIDField(
        source="tenancy.property_unit_id",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Occupant
        fields = [
            "id",
            "organization_id",
            "tenancy",
            "agreement_reference",
            "tenant_id",
            "tenant_name",
            "property_id",
            "property_name",
            "property_unit_id",
            "full_name",
            "relationship",
            "contact_number",
            "is_primary_contact",
            "is_authorized_occupant",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "agreement_reference",
            "tenant_id",
            "tenant_name",
            "property_id",
            "property_name",
            "property_unit_id",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "contact_number": {"required": False, "allow_blank": True},
            "is_primary_contact": {"required": False},
            "is_authorized_occupant": {"required": False},
            "notes": {"required": False, "allow_blank": True},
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

    def get_tenant_name(self, obj):
        return f"{obj.tenancy.tenant.first_name} {obj.tenancy.tenant.last_name}".strip()

    def validate(self, attrs):
        tenancy = attrs.get("tenancy", self.instance.tenancy if self.instance else None)
        candidate = Occupant(
            tenancy=tenancy,
            full_name=attrs.get("full_name", self.instance.full_name if self.instance else ""),
            relationship=attrs.get(
                "relationship",
                self.instance.relationship if self.instance else "",
            ),
            contact_number=attrs.get(
                "contact_number",
                self.instance.contact_number if self.instance else "",
            ),
            is_primary_contact=attrs.get(
                "is_primary_contact",
                self.instance.is_primary_contact if self.instance else False,
            ),
            is_authorized_occupant=attrs.get(
                "is_authorized_occupant",
                self.instance.is_authorized_occupant if self.instance else True,
            ),
            notes=attrs.get("notes", self.instance.notes if self.instance else ""),
        )
        if self.instance:
            candidate.pk = self.instance.pk
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return attrs
