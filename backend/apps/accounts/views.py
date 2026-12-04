from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.authtoken.models import Token
from apps.organizations.models import OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from common.responses import success_response, error_response
from common.throttling import AuthRateThrottle
from .invitations import is_organization_invitation_token_valid
from common.authentication import (
    is_token_expired,
    get_token_lifetime,
    get_token_remaining_seconds,
)
from .serializers import (
    UserRegistrationSerializer,
    UserLoginSerializer,
    UserProfileSerializer,
    ResidentNotificationPreferenceSerializer,
    ChangePasswordSerializer,
    PasswordResetRequestSerializer,
    PasswordResetValidateTokenSerializer,
    PasswordResetConfirmSerializer,
    TenantInvitationValidateSerializer,
    TenantInvitationAcceptSerializer,
    OrganizationInvitationValidateSerializer,
    OrganizationInvitationAcceptSerializer,
)
from .models import PortalSessionToken, ResidentNotificationPreference

User = get_user_model()


class RegisterView(APIView):
    """
    Register a new user, organization workspace, and organization administrator.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    @transaction.atomic
    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Registration failed. Please check the provided details.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = serializer.save()
        token = PortalSessionToken.objects.create(
            user=user,
            portal=PortalSessionToken.Portal.MANAGEMENT,
        )

        user_data = UserProfileSerializer(user).data

        return success_response(
            message="User account registered successfully.",
            data={
                "token": token.key,
                "user": user_data,
            },
            status_code=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """
    Authenticate user with email and password, returning authentication token
    and user profile with organization memberships.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = UserLoginSerializer(
            data=request.data,
            context={"request": request},
        )
        if not serializer.is_valid():
            return error_response(
                message="Unable to log in with provided credentials.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = serializer.validated_data["user"]
        portal = serializer.validated_data["portal"]
        if portal == "legacy":
            token, _ = Token.objects.get_or_create(user=user)
        else:
            token = PortalSessionToken.objects.create(user=user, portal=portal)

        # Retrieve organization memberships if organizations app is present
        memberships_data = []
        if hasattr(user, "memberships"):
            memberships_data = [
                {
                    "organization_id": str(m.organization.id),
                    "organization_name": m.organization.name,
                    "organization_slug": m.organization.slug,
                    "role": m.role,
                    "status": m.status,
                    "is_default": m.is_default,
                }
                for m in user.memberships.select_related("organization").filter(status="ACTIVE")
            ]

        user_data = UserProfileSerializer(user).data
        user_data["memberships"] = memberships_data

        return success_response(
            message="Login successful.",
            data={
                "token": token.key,
                "user": user_data,
            },
            status_code=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """
    Invalidate the current user's authentication token.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if isinstance(request.auth, PortalSessionToken):
            request.auth.delete()
        else:
            Token.objects.filter(key=getattr(request.auth, "key", "")).delete()
        return success_response(
            message="Successfully logged out.",
            data=None,
            status_code=status.HTTP_200_OK,
        )


class UserProfileView(APIView):
    """
    Retrieve or update the authenticated user's profile.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user)
        user_data = serializer.data

        # Include memberships
        memberships_data = []
        if hasattr(request.user, "memberships"):
            memberships_data = [
                {
                    "organization_id": str(m.organization.id),
                    "organization_name": m.organization.name,
                    "organization_slug": m.organization.slug,
                    "role": m.role,
                    "status": m.status,
                    "is_default": m.is_default,
                }
                for m in request.user.memberships.select_related("organization").filter(status="ACTIVE")
            ]
        user_data["memberships"] = memberships_data

        return success_response(
            message="User profile retrieved successfully.",
            data=user_data,
            status_code=status.HTTP_200_OK,
        )

    def patch(self, request):
        serializer = UserProfileSerializer(
            request.user,
            data=request.data,
            partial=True,
        )
        if not serializer.is_valid():
            return error_response(
                message="Profile update failed.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        updated_user = serializer.save()
        return success_response(
            message="Profile updated successfully.",
            data=UserProfileSerializer(updated_user).data,
            status_code=status.HTTP_200_OK,
        )


class ResidentNotificationPreferenceView(APIView):
    """
    Retrieve or update notification categories for the authenticated account.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        preferences, _ = ResidentNotificationPreference.objects.get_or_create(
            user=request.user,
        )
        return success_response(
            message="Notification preferences retrieved successfully.",
            data=ResidentNotificationPreferenceSerializer(preferences).data,
            status_code=status.HTTP_200_OK,
        )

    def patch(self, request):
        preferences, _ = ResidentNotificationPreference.objects.get_or_create(
            user=request.user,
        )
        serializer = ResidentNotificationPreferenceSerializer(
            preferences,
            data=request.data,
            partial=True,
        )
        if not serializer.is_valid():
            return error_response(
                message="Notification preference update failed.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        updated_preferences = serializer.save()
        return success_response(
            message="Notification preferences updated successfully.",
            data=ResidentNotificationPreferenceSerializer(updated_preferences).data,
            status_code=status.HTTP_200_OK,
        )


class ChangePasswordView(APIView):
    """
    Change password for the authenticated user.
    """
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={"request": request},
        )
        if not serializer.is_valid():
            return error_response(
                message="Password change failed.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        new_password = serializer.validated_data["new_password"]
        request.user.set_password(new_password)
        request.user.save()

        # Rotate token
        Token.objects.filter(user=request.user).delete()
        PortalSessionToken.objects.filter(user=request.user).delete()
        if isinstance(request.auth, PortalSessionToken):
            new_token = PortalSessionToken.objects.create(
                user=request.user,
                portal=request.auth.portal,
            )
        else:
            new_token = Token.objects.create(user=request.user)

        return success_response(
            message="Password changed successfully.",
            data={"token": new_token.key},
            status_code=status.HTTP_200_OK,
        )


class VerifyTokenView(APIView):
    """
    Verify the validity of an authentication token and return its remaining lifetime.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        token = getattr(request, "auth", None)
        if not token:
            return error_response(
                message="No active token found in request.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        remaining = get_token_remaining_seconds(token)
        return success_response(
            message="Token is valid.",
            data={
                "is_valid": True,
                "remaining_seconds": remaining,
                "created_at": token.created,
                "expires_at": token.created + get_token_lifetime(),
                "user": UserProfileSerializer(request.user).data,
            },
            status_code=status.HTTP_200_OK,
        )


class PasswordResetRequestView(APIView):
    """
    Request a password reset link sent to the user's registered email address.
    Always returns a generic success response to prevent email enumeration.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid email address.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        email = serializer.validated_data["email"]
        portal = serializer.validated_data["portal"]
        user = User.objects.filter(email__iexact=email, is_active=True).first()

        if user:
            token = default_token_generator.make_token(user)
            uid = urlsafe_base64_encode(force_bytes(user.pk))

            portal_urls = {
                PortalSessionToken.Portal.MANAGEMENT: settings.MANAGEMENT_PORTAL_URL,
                PortalSessionToken.Portal.OPERATIONS: settings.OPERATIONS_PORTAL_URL,
                PortalSessionToken.Portal.RESIDENT: settings.RESIDENT_PORTAL_URL,
            }
            reset_url = (
                f"{portal_urls[portal].rstrip('/')}/reset-password"
                f"?uid={uid}&token={token}"
            )

            context = {
                "user": user,
                "reset_url": reset_url,
                "token": token,
                "uid": uid,
            }

            subject = "Reset Your Password — BSK City Platform"
            text_body = render_to_string("emails/password_reset.txt", context)
            html_body = render_to_string("emails/password_reset.html", context)

            from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "BSK City <noreply@bskcity.com>")
            email_msg = EmailMultiAlternatives(
                subject=subject,
                body=text_body,
                from_email=from_email,
                to=[user.email],
            )
            email_msg.attach_alternative(html_body, "text/html")
            email_msg.send(fail_silently=False)

        return success_response(
            message="If an account with this email exists, a password reset link has been sent.",
            data=None,
            status_code=status.HTTP_200_OK,
        )


class PasswordResetValidateTokenView(APIView):
    """
    Validate whether a password reset token and uid are valid before showing the reset form.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = PasswordResetValidateTokenSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid or expired password reset link.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = serializer.validated_data["user"]
        return success_response(
            message="Token is valid.",
            data={"email": user.email, "is_valid": True},
            status_code=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    """
    Set a new password using a validated password reset token.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(
            data=request.data,
            context={"request": request},
        )
        if not serializer.is_valid():
            return error_response(
                message="Password reset failed. Please check the details and try again.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = serializer.validated_data["user"]
        new_password = serializer.validated_data["new_password"]

        user.set_password(new_password)
        user.save()

        # Invalidate existing auth tokens across all devices
        Token.objects.filter(user=user).delete()
        PortalSessionToken.objects.filter(user=user).delete()

        return success_response(
            message="Password has been reset successfully. You can now log in with your new password.",
            data=None,
            status_code=status.HTTP_200_OK,
        )


class TenantInvitationValidateView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = TenantInvitationValidateSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid or expired invitation link.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = serializer.validated_data["user"]
        membership = serializer.validated_data["membership_record"]
        return success_response(
            message="Invitation is valid.",
            data={
                "email": user.email,
                "organization_name": membership.organization.name,
            },
            status_code=status.HTTP_200_OK,
        )


class TenantInvitationAcceptView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    @transaction.atomic
    def post(self, request):
        serializer = TenantInvitationAcceptSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Unable to activate the account. Please check the invitation and password.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        submitted_user = serializer.validated_data["user"]
        submitted_membership = serializer.validated_data["membership_record"]
        try:
            user = User.objects.select_for_update().get(
                pk=submitted_user.pk,
                is_active=False,
            )
            membership = OrganizationMembership.objects.select_for_update().get(
                pk=submitted_membership.pk,
                user=user,
                role=MembershipRole.TENANT,
                status=MembershipStatus.PENDING,
                is_deleted=False,
            )
        except (User.DoesNotExist, OrganizationMembership.DoesNotExist):
            return error_response(
                message="Invalid or expired invitation link.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user.set_password(serializer.validated_data["password"])
        user.is_active = True
        user.is_email_verified = True
        user.save(update_fields=["password", "is_active", "is_email_verified", "updated_at"])

        membership.status = MembershipStatus.ACTIVE
        membership.joined_at = timezone.now()
        membership.save(update_fields=["status", "joined_at", "updated_at"])
        Token.objects.filter(user=user).delete()
        PortalSessionToken.objects.filter(user=user).delete()

        return success_response(
            message="Account activated. You can now sign in to the resident portal.",
            data=None,
            status_code=status.HTTP_200_OK,
        )


class OrganizationInvitationValidateView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = OrganizationInvitationValidateSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid or expired organization invitation.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        invitation_user = serializer.validated_data["user"]
        membership = serializer.validated_data["membership_record"]
        return success_response(
            message="Organization invitation is valid.",
            data={
                "email": invitation_user.email,
                "organization_name": membership.organization.name,
                "role": membership.role,
                "role_display": membership.get_role_display(),
                "requires_password": serializer.validated_data["requires_password"],
            },
            status_code=status.HTTP_200_OK,
        )


class OrganizationInvitationAcceptView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    @transaction.atomic
    def post(self, request):
        serializer = OrganizationInvitationAcceptSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Unable to accept the organization invitation.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        submitted_user = serializer.validated_data["user"]
        submitted_membership = serializer.validated_data["membership_record"]
        try:
            user = User.objects.select_for_update().get(pk=submitted_user.pk)
            membership = OrganizationMembership.objects.select_for_update().get(
                pk=submitted_membership.pk,
                user=user,
                role__in=OrganizationInvitationValidateSerializer.allowed_roles,
                status=MembershipStatus.PENDING,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            )
        except (User.DoesNotExist, OrganizationMembership.DoesNotExist):
            return error_response(
                message="Invalid or expired organization invitation.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if (
            user.is_active != submitted_user.is_active
            or not is_organization_invitation_token_valid(
                serializer.validated_data["token"],
                user,
                membership,
            )
        ):
            return error_response(
                message="Invalid or expired organization invitation.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if not user.is_active:
            user.set_password(serializer.validated_data["password"])
            user.is_active = True
        user.is_email_verified = True
        user.save(update_fields=["password", "is_active", "is_email_verified", "updated_at"])

        membership.status = MembershipStatus.ACTIVE
        membership.joined_at = timezone.now()
        if not user.memberships.filter(
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
        ).exclude(pk=membership.pk).exists():
            membership.is_default = True
        membership.save(
            update_fields=["status", "joined_at", "is_default", "updated_at"]
        )

        portal = (
            PortalSessionToken.Portal.MANAGEMENT
            if membership.role == MembershipRole.FINANCE_OFFICER
            else PortalSessionToken.Portal.OPERATIONS
        )
        session_token = PortalSessionToken.objects.create(user=user, portal=portal)
        user_data = UserProfileSerializer(user).data
        return success_response(
            message=f"Invitation accepted. You are signed in to the {portal.title()} Portal.",
            data={"token": session_token.key, "user": user_data},
            status_code=status.HTTP_200_OK,
        )

