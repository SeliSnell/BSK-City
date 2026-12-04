from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.utils.http import urlsafe_base64_decode
from django.utils.encoding import force_str
from rest_framework import serializers

from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from .models import ResidentNotificationPreference
from .models import PortalSessionToken
from .invitations import is_organization_invitation_token_valid

User = get_user_model()


class UserRegistrationSerializer(serializers.ModelSerializer):
    """
    Serializer for creating a new user account.
    """
    password = serializers.CharField(
        write_only=True,
        required=True,
        style={"input_type": "password"},
    )
    password_confirm = serializers.CharField(
        write_only=True,
        required=True,
        style={"input_type": "password"},
    )
    organization_name = serializers.CharField(
        write_only=True,
        required=True,
        max_length=255,
    )

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "password",
            "password_confirm",
            "first_name",
            "last_name",
            "phone_number",
            "organization_name",
        ]
        read_only_fields = ["id"]

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email address already exists.")
        return normalized

    def validate(self, attrs):
        organization_name = attrs.get("organization_name", "").strip()
        if not organization_name:
            raise serializers.ValidationError(
                {"organization_name": "Organization name cannot be blank."}
            )
        attrs["organization_name"] = organization_name

        if attrs.get("password") != attrs.get("password_confirm"):
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})

        # Validate password strength against Django configured validators
        user = User(email=attrs.get("email"))
        validate_password(attrs.get("password"), user=user)

        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        organization_name = validated_data.pop("organization_name")
        with transaction.atomic():
            user = User.objects.create_user(
                email=validated_data["email"],
                password=validated_data["password"],
                first_name=validated_data.get("first_name", ""),
                last_name=validated_data.get("last_name", ""),
                phone_number=validated_data.get("phone_number", ""),
            )
            organization = Organization.objects.create(
                name=organization_name,
                email=user.email,
                phone=user.phone_number,
            )
            OrganizationMembership.objects.create(
                organization=organization,
                user=user,
                role=MembershipRole.ORG_ADMIN,
                is_default=True,
            )
        return user


class UserLoginSerializer(serializers.Serializer):
    """
    Serializer for authenticating users via email and password.
    """
    email = serializers.EmailField(required=True)
    password = serializers.CharField(
        required=True,
        write_only=True,
        style={"input_type": "password"},
    )
    portal = serializers.ChoiceField(
        choices=[("legacy", "Legacy API session"), *PortalSessionToken.Portal.choices],
        required=False,
        default="legacy",
    )

    def validate(self, attrs):
        email = attrs.get("email", "").strip().lower()
        password = attrs.get("password")

        user = authenticate(
            request=self.context.get("request"),
            email=email,
            password=password,
        )

        if not user:
            # Fallback check: if user exists but inactive vs invalid credentials
            user_exists = User.objects.filter(email__iexact=email).first()
            if user_exists and not user_exists.is_active:
                raise serializers.ValidationError("This user account is inactive. Please contact support.")
            raise serializers.ValidationError("Invalid email address or password.")

        if not user.is_active:
            raise serializers.ValidationError("This user account is inactive. Please contact support.")

        attrs["user"] = user
        return attrs


class UserProfileSerializer(serializers.ModelSerializer):
    """
    Serializer for viewing and updating the current user's profile.
    """
    full_name = serializers.CharField(read_only=True)
    short_name = serializers.CharField(read_only=True)
    memberships = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "short_name",
            "phone_number",
            "avatar",
            "is_active",
            "is_staff",
            "is_superuser",
            "is_email_verified",
            "date_joined",
            "memberships",
        ]
        read_only_fields = [
            "id",
            "email",
            "is_staff",
            "is_superuser",
            "is_email_verified",
            "date_joined",
            "memberships",
        ]

    def get_memberships(self, obj):
        from apps.organizations.serializers import UserMembershipSummarySerializer

        memberships = obj.memberships.filter(
            is_deleted=False,
            organization__is_deleted=False,
        ).select_related("organization")
        return UserMembershipSummarySerializer(memberships, many=True).data


class ResidentNotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResidentNotificationPreference
        fields = [
            "rent_due",
            "tenancy_expiring",
            "maintenance_updates",
            "announcements",
        ]


class ChangePasswordSerializer(serializers.Serializer):
    """
    Serializer for updating the authenticated user's password.
    """
    old_password = serializers.CharField(
        required=True,
        write_only=True,
        style={"input_type": "password"},
    )
    new_password = serializers.CharField(
        required=True,
        write_only=True,
        style={"input_type": "password"},
    )
    new_password_confirm = serializers.CharField(
        required=True,
        write_only=True,
        style={"input_type": "password"},
    )

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Incorrect current password.")
        return value

    def validate(self, attrs):
        if attrs.get("new_password") != attrs.get("new_password_confirm"):
            raise serializers.ValidationError(
                {"new_password_confirm": "New passwords do not match."}
            )

        user = self.context["request"].user
        validate_password(attrs.get("new_password"), user=user)

        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    """
    Serializer for initiating a password reset request.
    """
    email = serializers.EmailField(required=True)
    portal = serializers.ChoiceField(
        choices=PortalSessionToken.Portal.choices,
        required=False,
        default="management",
    )

    def validate_email(self, value):
        return value.strip().lower()


class PasswordResetValidateTokenSerializer(serializers.Serializer):
    """
    Serializer for verifying whether a password reset token and uid are valid.
    """
    uid = serializers.CharField(required=True)
    token = serializers.CharField(required=True)

    def validate(self, attrs):
        uid = attrs.get("uid")
        token = attrs.get("token")

        try:
            user_id = force_str(urlsafe_base64_decode(uid))
            user = User.objects.get(pk=user_id)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise serializers.ValidationError("Invalid or expired password reset link.")

        if not default_token_generator.check_token(user, token):
            raise serializers.ValidationError("Invalid or expired password reset link.")

        if not user.is_active:
            raise serializers.ValidationError("This user account is inactive.")

        attrs["user"] = user
        return attrs


class PasswordResetConfirmSerializer(serializers.Serializer):
    """
    Serializer for completing a password reset with a validated token.
    """
    uid = serializers.CharField(required=True)
    token = serializers.CharField(required=True)
    new_password = serializers.CharField(
        required=True,
        write_only=True,
        style={"input_type": "password"},
    )
    new_password_confirm = serializers.CharField(
        required=True,
        write_only=True,
        style={"input_type": "password"},
    )

    def validate(self, attrs):
        if attrs.get("new_password") != attrs.get("new_password_confirm"):
            raise serializers.ValidationError(
                {"new_password_confirm": "New passwords do not match."}
            )

        uid = attrs.get("uid")
        token = attrs.get("token")

        try:
            user_id = force_str(urlsafe_base64_decode(uid))
            user = User.objects.get(pk=user_id)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise serializers.ValidationError("Invalid or expired password reset link.")

        if not default_token_generator.check_token(user, token):
            raise serializers.ValidationError("Invalid or expired password reset link.")

        if not user.is_active:
            raise serializers.ValidationError("This user account is inactive.")

        validate_password(attrs.get("new_password"), user=user)

        attrs["user"] = user
        return attrs


class TenantInvitationValidateSerializer(serializers.Serializer):
    uid = serializers.CharField(required=True)
    membership = serializers.CharField(required=True)
    token = serializers.CharField(required=True)

    def validate(self, attrs):
        try:
            user_id = force_str(urlsafe_base64_decode(attrs["uid"]))
            user = User.objects.get(pk=user_id, is_active=False)
            membership_id = force_str(urlsafe_base64_decode(attrs["membership"]))
            membership = OrganizationMembership.objects.select_related(
                "organization"
            ).get(
                pk=membership_id,
                user=user,
                role=MembershipRole.TENANT,
                status=MembershipStatus.PENDING,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            )
        except (
            TypeError,
            ValueError,
            OverflowError,
            User.DoesNotExist,
            OrganizationMembership.DoesNotExist,
        ):
            raise serializers.ValidationError("Invalid or expired invitation link.")

        if not default_token_generator.check_token(user, attrs["token"]):
            raise serializers.ValidationError("Invalid or expired invitation link.")

        from apps.tenants.models import Tenant

        if not Tenant.objects.filter(
            user=user,
            organization=membership.organization,
            is_deleted=False,
        ).exists():
            raise serializers.ValidationError("Invalid or expired invitation link.")

        attrs["user"] = user
        attrs["membership_record"] = membership
        return attrs


class TenantInvitationAcceptSerializer(TenantInvitationValidateSerializer):
    password = serializers.CharField(
        required=True,
        write_only=True,
        style={"input_type": "password"},
    )
    password_confirm = serializers.CharField(
        required=True,
        write_only=True,
        style={"input_type": "password"},
    )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        validate_password(attrs["password"], user=attrs["user"])
        return attrs


class OrganizationInvitationValidateSerializer(serializers.Serializer):
    uid = serializers.CharField(required=True)
    membership = serializers.CharField(required=True)
    token = serializers.CharField(required=True)

    allowed_roles = {
        MembershipRole.PROPERTY_MANAGER,
        MembershipRole.FINANCE_OFFICER,
        MembershipRole.ESTATE_OFFICER,
        MembershipRole.CONTRACTOR,
    }

    def validate(self, attrs):
        try:
            user_id = force_str(urlsafe_base64_decode(attrs["uid"]))
            user = User.objects.get(pk=user_id)
            membership_id = force_str(urlsafe_base64_decode(attrs["membership"]))
            membership = OrganizationMembership.objects.select_related(
                "organization"
            ).get(
                pk=membership_id,
                user=user,
                role__in=self.allowed_roles,
                status=MembershipStatus.PENDING,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            )
        except (
            TypeError,
            ValueError,
            OverflowError,
            User.DoesNotExist,
            OrganizationMembership.DoesNotExist,
        ):
            raise serializers.ValidationError("Invalid or expired invitation link.")

        if not is_organization_invitation_token_valid(attrs["token"], user, membership):
            raise serializers.ValidationError("Invalid or expired invitation link.")
        if not user.is_active and user.has_usable_password():
            raise serializers.ValidationError("This account is inactive and requires administrator assistance.")

        attrs["user"] = user
        attrs["membership_record"] = membership
        attrs["requires_password"] = not user.is_active
        return attrs


class OrganizationInvitationAcceptSerializer(OrganizationInvitationValidateSerializer):
    password = serializers.CharField(required=False, write_only=True, style={"input_type": "password"})
    password_confirm = serializers.CharField(required=False, write_only=True, style={"input_type": "password"})

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs["requires_password"]:
            if not attrs.get("password") or not attrs.get("password_confirm"):
                raise serializers.ValidationError(
                    {"password": "Create a password to activate your new account."}
                )
            if attrs["password"] != attrs["password_confirm"]:
                raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
            validate_password(attrs["password"], user=attrs["user"])
        elif attrs.get("password") or attrs.get("password_confirm"):
            raise serializers.ValidationError(
                {"password": "This email already has an account. Sign in with its existing password."}
            )
        return attrs

