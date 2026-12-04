import zoneinfo
from django.contrib.auth import get_user_model
from django.core.validators import validate_slug
from rest_framework import serializers
from .models import (
    Organization,
    OrganizationMembership,
    MembershipRole,
    MembershipStatus,
    OrganizationType,
    SubscriptionStatus,
)

User = get_user_model()


class OrganizationSerializer(serializers.ModelSerializer):
    """
    Detailed serializer for Organization model supporting create, retrieve, and update.
    """
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "slug",
            "organization_type",
            "logo",
            "logo_url",
            "email",
            "phone",
            "address",
            "country",
            "currency",
            "timezone",
            "subscription_status",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        extra_kwargs = {
            "slug": {"required": False, "allow_blank": True},
            "logo": {"required": False, "allow_null": True, "write_only": True},
        }

    def get_logo_url(self, obj):
        if obj.logo:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.logo.url)
            return obj.logo.url
        return None

    def validate_name(self, value):
        trimmed = value.strip()
        if not trimmed:
            raise serializers.ValidationError("Organization name cannot be blank.")
        return trimmed

    def validate_slug(self, value):
        if value:
            val = value.strip().lower()
            validate_slug(val)
            qs = Organization.all_objects.filter(slug=val)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("An organization with this slug already exists.")
            return val
        return value

    def validate_currency(self, value):
        val = value.strip().upper()
        if len(val) < 3 or len(val) > 5:
            raise serializers.ValidationError("Currency code must be between 3 and 5 characters (e.g. GHS, USD).")
        return val

    def validate_timezone(self, value):
        val = value.strip()
        available = zoneinfo.available_timezones()
        if val not in available:
            raise serializers.ValidationError(
                f"'{val}' is not a valid IANA timezone (e.g. Africa/Accra, UTC)."
            )
        return val


class OrganizationListSerializer(serializers.ModelSerializer):
    """
    Lightweight serializer for listing organizations with essential fields.
    """
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "slug",
            "organization_type",
            "logo_url",
            "email",
            "phone",
            "country",
            "currency",
            "timezone",
            "subscription_status",
            "is_active",
            "created_at",
        ]

    def get_logo_url(self, obj):
        if obj.logo:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.logo.url)
            return obj.logo.url
        return None


class UserMembershipSummarySerializer(serializers.ModelSerializer):
    """
    Summary serializer for embedding user memberships in auth and profile endpoints.
    """
    organization_id = serializers.UUIDField(source="organization.id", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    organization_slug = serializers.CharField(source="organization.slug", read_only=True)
    organization_type = serializers.CharField(source="organization.organization_type", read_only=True)
    organization_currency = serializers.CharField(source="organization.currency", read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    portal_access = serializers.SerializerMethodField()

    class Meta:
        model = OrganizationMembership
        fields = [
            "id",
            "organization_id",
            "organization_name",
            "organization_slug",
            "organization_type",
            "organization_currency",
            "role",
            "role_display",
            "status",
            "status_display",
            "portal_access",
            "is_default",
            "joined_at",
        ]
        read_only_fields = fields

    def get_portal_access(self, obj):
        from .roles import get_role_portal_info
        return get_role_portal_info(obj.role)


class OrganizationMembershipSerializer(serializers.ModelSerializer):
    """
    Detailed serializer for OrganizationMembership operations.
    """
    organization_id = serializers.UUIDField(source="organization.id", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    organization_slug = serializers.CharField(source="organization.slug", read_only=True)
    organization_type = serializers.CharField(source="organization.organization_type", read_only=True)
    organization_currency = serializers.CharField(source="organization.currency", read_only=True)
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True)
    user_full_name = serializers.CharField(source="user.full_name", read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = OrganizationMembership
        fields = [
            "id",
            "organization",
            "organization_id",
            "organization_name",
            "organization_slug",
            "organization_type",
            "organization_currency",
            "user",
            "user_id",
            "user_email",
            "user_full_name",
            "role",
            "role_display",
            "status",
            "status_display",
            "is_default",
            "joined_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "organization_name",
            "organization_slug",
            "organization_type",
            "organization_currency",
            "user_id",
            "user_email",
            "user_full_name",
            "role_display",
            "status_display",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        organization = attrs.get("organization") or (self.instance.organization if self.instance else None)
        user = attrs.get("user") or (self.instance.user if self.instance else None)

        if not self.instance and organization and user:
            # Check unique active membership
            if OrganizationMembership.objects.filter(
                organization=organization,
                user=user,
                is_deleted=False,
            ).exists():
                raise serializers.ValidationError("This user is already a member of this organization.")

        return attrs


class AddOrganizationMemberSerializer(serializers.Serializer):
    """
    Serializer specifically for adding a member to an organization via email or user UUID.
    """
    email = serializers.EmailField(required=False)
    user_id = serializers.UUIDField(required=False)
    role = serializers.ChoiceField(
        choices=MembershipRole.choices,
        default=MembershipRole.ORG_ADMIN,
    )
    status = serializers.ChoiceField(
        choices=MembershipStatus.choices,
        default=MembershipStatus.ACTIVE,
    )
    is_default = serializers.BooleanField(default=False)

    def validate(self, attrs):
        email = attrs.get("email")
        user_id = attrs.get("user_id")

        if not email and not user_id:
            raise serializers.ValidationError("Either 'email' or 'user_id' must be provided.")

        user = None
        if user_id:
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                raise serializers.ValidationError({"user_id": "User with this ID does not exist."})
        elif email:
            normalized_email = email.strip().lower()
            try:
                user = User.objects.get(email__iexact=normalized_email)
            except User.DoesNotExist:
                raise serializers.ValidationError({"email": f"No user registered with email '{email}'."})

        organization = self.context.get("organization")
        if not organization:
            raise serializers.ValidationError("Organization context is required.")

        # Check existing active membership
        if OrganizationMembership.objects.filter(
            organization=organization,
            user=user,
            is_deleted=False,
        ).exists():
            raise serializers.ValidationError(
                {"email": f"User '{user.email}' is already an active member of this organization."}
            )

        attrs["resolved_user"] = user
        return attrs

    def create(self, validated_data):
        organization = self.context["organization"]
        user = validated_data["resolved_user"]
        role = validated_data.get("role", MembershipRole.ORG_ADMIN)
        status_val = validated_data.get("status", MembershipStatus.ACTIVE)
        is_default = validated_data.get("is_default", False)

        membership = OrganizationMembership.objects.create(
            organization=organization,
            user=user,
            role=role,
            status=status_val,
            is_default=is_default,
        )
        return membership


class OrganizationMemberInvitationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(
        choices=[
            (MembershipRole.PROPERTY_MANAGER, "Property Manager"),
            (MembershipRole.FINANCE_OFFICER, "Finance Officer"),
            (MembershipRole.ESTATE_OFFICER, "Estate Officer"),
            (MembershipRole.CONTRACTOR, "Contractor"),
        ]
    )
    first_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=32)

    def validate_email(self, value):
        return value.strip().lower()


class OrganizationSwitchSerializer(serializers.Serializer):
    """Validate the organization a user wants to activate for subsequent requests."""

    organization_id = serializers.UUIDField()
