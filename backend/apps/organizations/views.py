import uuid
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, status, viewsets
from rest_framework.decorators import action
from common.pagination import StandardResultsSetPagination
from common.permissions import OrganizationScopedQuerySetMixin
from common.responses import error_response, success_response
from apps.accounts.invitations import create_organization_invitation_token
from .models import Organization, OrganizationMembership
from .roles import MembershipRole, MembershipStatus, ROLE_METADATA
from .serializers import (
    AddOrganizationMemberSerializer,
    OrganizationListSerializer,
    OrganizationMembershipSerializer,
    OrganizationMemberInvitationSerializer,
    OrganizationSwitchSerializer,
    OrganizationSerializer,
)

User = get_user_model()


class OrganizationViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing Organization entities.
    Provides standard CRUD operations:
    - GET /api/v1/organizations/ (list, paginated, filterable, searchable)
    - POST /api/v1/organizations/ (create)
    - GET /api/v1/organizations/{lookup}/ (retrieve by UUID or slug)
    - PUT /api/v1/organizations/{lookup}/ (full update - Org Admin / Super Admin)
    - PATCH /api/v1/organizations/{lookup}/ (partial update - Org Admin / Super Admin)
    - DELETE /api/v1/organizations/{lookup}/ (soft delete - Org Admin / Super Admin)
    - GET /api/v1/organizations/{lookup}/members/ (list organization members)
    - POST /api/v1/organizations/{lookup}/members/ (add member - Org Admin / Super Admin)
    - GET /api/v1/organizations/roles/ (list the 8 platform roles and permissions)
    """

    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["organization_type", "is_active", "country", "currency", "subscription_status"]
    search_fields = ["name", "slug", "email", "phone"]
    ordering_fields = ["name", "created_at", "updated_at"]
    ordering = ["name"]
    lookup_url_kwarg = "lookup"
    lookup_value_regex = r"[0-9a-zA-Z_-]+"

    def get_serializer_class(self):
        if self.action == "list":
            return OrganizationListSerializer
        return OrganizationSerializer

    def get_queryset(self):
        user = self.request.user
        include_deleted = self.request.query_params.get("include_deleted", "").lower() in ("true", "1")

        if user.is_authenticated and user.is_superuser:
            if include_deleted:
                return Organization.all_objects.all()
            return Organization.objects.all()

        accessible_organization_ids = user.memberships.filter(
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
            organization__is_active=True,
            organization__is_deleted=False,
        ).values_list("organization_id", flat=True)
        return Organization.objects.filter(
            id__in=accessible_organization_ids,
            is_active=True,
        )

    def get_object(self):
        queryset = self.filter_queryset(self.get_queryset())
        lookup_val = self.kwargs.get(self.lookup_url_kwarg or self.lookup_field)

        # Check if lookup_val is a valid UUID
        is_uuid = False
        try:
            uuid.UUID(str(lookup_val))
            is_uuid = True
        except (ValueError, AttributeError):
            is_uuid = False

        if is_uuid:
            filter_kwargs = {"id": lookup_val}
        else:
            filter_kwargs = {"slug__iexact": lookup_val}

        obj = get_object_or_404(queryset, **filter_kwargs)
        self.check_object_permissions(self.request, obj)
        return obj

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create organization. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        org = serializer.save()

        # Automatically assign creator as ORG_ADMIN with default organization status
        if request.user and request.user.is_authenticated:
            OrganizationMembership.objects.get_or_create(
                organization=org,
                user=request.user,
                defaults={
                    "role": MembershipRole.ORG_ADMIN,
                    "is_default": not request.user.memberships.filter(
                        is_default=True, is_deleted=False
                    ).exists(),
                },
            )

        response_serializer = OrganizationSerializer(org, context={"request": request})
        return success_response(
            data=response_serializer.data,
            message="Organization created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return success_response(
            data=serializer.data,
            message="Organization retrieved successfully.",
            status_code=status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        # Permission check: Org Admin or Super Admin only
        is_admin = request.user.is_superuser or instance.memberships.filter(
            user=request.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
        ).exists()
        if not is_admin:
            return error_response(
                message="You do not have permission to modify this organization.",
                errors={"detail": "Requires Organization Administrator privileges."},
                status_code=status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update organization. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        org = serializer.save()
        response_serializer = OrganizationSerializer(org, context={"request": request})
        return success_response(
            data=response_serializer.data,
            message="Organization updated successfully.",
            status_code=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        # Permission check: Org Admin or Super Admin only
        is_admin = request.user.is_superuser or instance.memberships.filter(
            user=request.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
        ).exists()
        if not is_admin:
            return error_response(
                message="You do not have permission to delete this organization.",
                errors={"detail": "Requires Organization Administrator privileges."},
                status_code=status.HTTP_403_FORBIDDEN,
            )

        instance.delete()
        return success_response(
            data=None,
            message="Organization deleted successfully.",
            status_code=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="roles")
    def roles(self, request):
        """
        List all 8 platform roles with their metadata, descriptions, permissions, and portal mappings.
        """
        return success_response(
            data=ROLE_METADATA,
            message="Platform roles retrieved successfully.",
            status_code=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["get", "post"], url_path="members")
    def members(self, request, lookup=None):
        """
        GET: List members belonging to this organization.
        POST: Add a user as a member to this organization (requires Org Admin or Super Admin).
        """
        organization = self.get_object()
        is_admin = request.user.is_superuser or organization.memberships.filter(
            user=request.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
        ).exists()
        if not is_admin:
            return error_response(
                message=(
                    "You do not have permission to add members to this organization."
                    if request.method == "POST"
                    else "You do not have permission to manage organization members."
                ),
                errors={"detail": "Requires Organization Administrator privileges."},
                status_code=status.HTTP_403_FORBIDDEN,
            )

        if request.method == "GET":
            memberships = organization.memberships.filter(
                is_deleted=False
            ).select_related("user", "organization")
            serializer = OrganizationMembershipSerializer(memberships, many=True)
            return success_response(
                data=serializer.data,
                message="Organization members retrieved successfully.",
                status_code=status.HTTP_200_OK,
            )

        elif request.method == "POST":
            serializer = AddOrganizationMemberSerializer(
                data=request.data,
                context={"request": request, "organization": organization},
            )
            if not serializer.is_valid():
                return error_response(
                    message="Failed to add member to organization.",
                    errors=serializer.errors,
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            membership = serializer.save()
            response_serializer = OrganizationMembershipSerializer(membership)
            return success_response(
                data=response_serializer.data,
                message="Member added to organization successfully.",
                status_code=status.HTTP_201_CREATED,
            )

    @action(detail=True, methods=["post"], url_path="members/invite")
    @transaction.atomic
    def invite_member(self, request, lookup=None):
        organization = self.get_object()
        is_admin = request.user.is_superuser or organization.memberships.filter(
            user=request.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
        ).exists()
        if not is_admin:
            return error_response(
                message="You do not have permission to invite organization members.",
                errors={"detail": "Requires Organization Administrator privileges."},
                status_code=status.HTTP_403_FORBIDDEN,
            )

        serializer = OrganizationMemberInvitationSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Unable to send the invitation. Please check the provided details.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        email = serializer.validated_data["email"]
        role = serializer.validated_data["role"]
        user = User.objects.filter(email__iexact=email).first()
        if user and not user.is_active and user.has_usable_password():
            return error_response(
                message="This account is currently inactive and cannot accept an invitation.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not user:
            user = User.objects.create_user(
                email=email,
                password=None,
                first_name=serializer.validated_data.get("first_name", ""),
                last_name=serializer.validated_data.get("last_name", ""),
                phone_number=serializer.validated_data.get("phone_number", ""),
                is_active=False,
            )

        membership = OrganizationMembership.all_objects.filter(
            organization=organization,
            user=user,
        ).first()
        if membership:
            if not membership.is_deleted and membership.status != MembershipStatus.PENDING:
                return error_response(
                    message="This account already has a membership in the organization.",
                    errors={"email": "Use the existing member record instead of sending a new invitation."},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            if membership.is_deleted:
                membership.restore()
            membership.role = role
            membership.status = MembershipStatus.PENDING
            membership.save(update_fields=["role", "status", "updated_at"])
        else:
            membership = OrganizationMembership.objects.create(
                organization=organization,
                user=user,
                role=role,
                status=MembershipStatus.PENDING,
            )

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        membership_uid = urlsafe_base64_encode(force_bytes(membership.pk))
        token = create_organization_invitation_token(user, membership)
        portal_url = (
            settings.MANAGEMENT_PORTAL_URL
            if role == MembershipRole.FINANCE_OFFICER
            else settings.OPERATIONS_PORTAL_URL
        )
        activation_path = (
            "/accept-invitation"
            if role == MembershipRole.FINANCE_OFFICER
            else "/activate-account"
        )
        activation_url = (
            f"{portal_url.rstrip('/')}{activation_path}"
            f"?uid={uid}&membership={membership_uid}&token={token}"
        )
        portal_name = (
            "Management Portal"
            if role == MembershipRole.FINANCE_OFFICER
            else "Operations Portal"
        )
        sent_count = send_mail(
            subject=f"Join {organization.name} on BSK City",
            message=(
                f"{request.user.full_name} invited you to join {organization.name} "
                f"as a {membership.get_role_display()}.\n\n"
                f"Accept your invitation and set up your {portal_name} access:\n"
                f"{activation_url}\n\n"
                "If you already have a BSK City account, this invitation will add the "
                "organization to your existing account."
            ),
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
            recipient_list=[user.email],
            fail_silently=False,
        )
        if sent_count != 1:
            raise RuntimeError("The invitation email could not be delivered.")
        return success_response(
            data=OrganizationMembershipSerializer(membership).data,
            message="Invitation sent successfully.",
            status_code=status.HTTP_200_OK,
        )


class OrganizationMembershipViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    """
    ViewSet for managing individual OrganizationMembership records.
    - GET /api/v1/organizations/memberships/ (list accessible memberships)
    - GET /api/v1/organizations/memberships/me/ (list current user's memberships)
    - GET /api/v1/organizations/memberships/{id}/ (retrieve membership detail)
    - PATCH /api/v1/organizations/memberships/{id}/ (update role, status, default)
    - DELETE /api/v1/organizations/memberships/{id}/ (soft delete membership)
    """

    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    serializer_class = OrganizationMembershipSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["role", "status", "is_default", "organization", "user"]
    search_fields = ["user__email", "user__first_name", "user__last_name", "organization__name"]
    ordering_fields = ["joined_at", "role", "created_at"]
    ordering = ["-joined_at"]

    def get_queryset(self):
        user = self.request.user
        include_deleted = self.request.query_params.get("include_deleted", "").lower() in ("true", "1")

        base_manager = OrganizationMembership.all_objects if include_deleted else OrganizationMembership.objects

        if user.is_authenticated and user.is_superuser:
            return base_manager.select_related("user", "organization")

        return self.get_organization_scoped_queryset(
            base_manager.select_related("user", "organization")
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return success_response(
            data=serializer.data,
            message="Membership retrieved successfully.",
            status_code=status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        # Permission check: Org Admin or Super Admin (or self updating is_default only)
        is_admin = request.user.is_superuser or instance.organization.memberships.filter(
            user=request.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
        ).exists()
        is_self_default_update = (
            instance.user == request.user and set(request.data.keys()).issubset({"is_default"})
        )
        if not (is_admin or is_self_default_update):
            return error_response(
                message="You do not have permission to modify this membership.",
                errors={"detail": "Requires Organization Administrator privileges."},
                status_code=status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update membership. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        membership = serializer.save()
        return success_response(
            data=serializer.data,
            message="Membership updated successfully.",
            status_code=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        is_admin = request.user.is_superuser or instance.organization.memberships.filter(
            user=request.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
        ).exists()
        if not is_admin:
            return error_response(
                message="You do not have permission to remove this member.",
                errors={"detail": "Requires Organization Administrator privileges."},
                status_code=status.HTTP_403_FORBIDDEN,
            )

        instance.delete()
        return success_response(
            data=None,
            message="Membership removed successfully.",
            status_code=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="me")
    def me(self, request):
        """List active memberships for the currently authenticated user."""
        memberships = request.user.memberships.filter(
            is_deleted=False,
            status=MembershipStatus.ACTIVE,
            organization__is_deleted=False,
            organization__is_active=True,
        ).select_related("organization")
        serializer = OrganizationMembershipSerializer(memberships, many=True)
        return success_response(
            data=serializer.data,
            message="Current user memberships retrieved successfully.",
            status_code=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["post"], url_path="switch")
    def switch(self, request):
        """
        Validate and return an organization context for the client to use on
        subsequent requests via the X-Organization-ID header.
        """
        serializer = OrganizationSwitchSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to switch organization. Please provide a valid organization ID.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        organization = Organization.objects.filter(
            id=serializer.validated_data["organization_id"],
            is_active=True,
            is_deleted=False,
        ).first()
        if not organization:
            return error_response(
                message="You do not have access to this organization.",
                errors={"detail": "An active organization membership is required."},
                status_code=status.HTTP_403_FORBIDDEN,
            )

        membership = None
        if not request.user.is_superuser:
            membership = request.user.memberships.filter(
                organization=organization,
                status=MembershipStatus.ACTIVE,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            ).select_related("organization").first()
            if not membership:
                return error_response(
                    message="You do not have access to this organization.",
                    errors={"detail": "An active organization membership is required."},
                    status_code=status.HTTP_403_FORBIDDEN,
                )

        request.active_organization = organization
        request.active_organization_id = str(organization.id)
        request.active_membership = membership
        return success_response(
            data={
                "organization_id": str(organization.id),
                "organization": OrganizationListSerializer(
                    organization, context={"request": request}
                ).data,
                "membership": OrganizationMembershipSerializer(membership).data
                if membership
                else None,
            },
            message="Organization context selected successfully.",
            status_code=status.HTTP_200_OK,
        )
