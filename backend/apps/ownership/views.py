from django.db.models import Q
from rest_framework import filters, permissions, status, viewsets
from rest_framework.exceptions import PermissionDenied
from django_filters.rest_framework import DjangoFilterBackend
from common.pagination import StandardResultsSetPagination
from common.permissions import (
    OrganizationScopedQuerySetMixin,
    get_active_membership,
    get_active_organization_id,
)
from common.responses import error_response, success_response
from apps.organizations.models import Organization
from apps.organizations.roles import MembershipRole
from .models import (
    PropertyManagementAssignment,
    PropertyOwner,
    PropertyOwnership,
)
from .serializers import (
    PropertyManagementAssignmentSerializer,
    PropertyOwnerSerializer,
    PropertyOwnershipSerializer,
)


class CanManagePropertyOwners(permissions.BasePermission):
    read_roles = {
        MembershipRole.ORG_ADMIN,
        MembershipRole.PROPERTY_MANAGER,
        MembershipRole.FINANCE_OFFICER,
        MembershipRole.ESTATE_OFFICER,
    }
    write_roles = {
        MembershipRole.ORG_ADMIN,
        MembershipRole.PROPERTY_MANAGER,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        membership = get_active_membership(request, view)
        allowed_roles = self.read_roles if request.method in permissions.SAFE_METHODS else self.write_roles
        return bool(membership and membership.role in allowed_roles)


class PropertyOwnerViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    organization_field = "managing_organization"
    queryset = PropertyOwner.objects.select_related(
        "managing_organization",
        "organization",
    ).filter(
        managing_organization__is_active=True,
        managing_organization__is_deleted=False,
    )
    serializer_class = PropertyOwnerSerializer
    permission_classes = [CanManagePropertyOwners]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["owner_type", "organization"]
    search_fields = [
        "full_name_or_company_name",
        "email",
        "phone",
    ]
    ordering_fields = ["full_name_or_company_name", "owner_type", "created_at"]
    ordering = ["full_name_or_company_name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied("Select an organization using the X-Organization-ID header.")
            return queryset.filter(managing_organization_id=organization_id)
        return self.get_organization_scoped_queryset(queryset)

    def get_active_organization(self):
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            organization = Organization.objects.filter(
                id=organization_id,
                is_active=True,
                is_deleted=False,
            ).first()
        else:
            membership = get_active_membership(self.request, self)
            organization = membership.organization if membership else None
        if not organization:
            raise PermissionDenied("An active organization membership is required.")
        return organization

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.user.is_authenticated:
            if self.request.user.is_superuser:
                organization_id = get_active_organization_id(self.request, self)
                if organization_id:
                    context["active_organization"] = Organization.objects.filter(
                        id=organization_id,
                        is_active=True,
                        is_deleted=False,
                    ).first()
            else:
                membership = get_active_membership(self.request, self)
                if membership:
                    context["membership"] = membership
                    context["active_organization"] = membership.organization
        return context

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Property owners retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        owner = self.get_object()
        return success_response(
            data=self.get_serializer(owner).data,
            message="Property owner retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create property owner. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        owner = serializer.save(managing_organization=self.get_active_organization())
        return success_response(
            data=self.get_serializer(owner).data,
            message="Property owner created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        owner = self.get_object()
        serializer = self.get_serializer(owner, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update property owner. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        owner = serializer.save()
        return success_response(
            data=self.get_serializer(owner).data,
            message="Property owner updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(data=None, message="Property owner deleted successfully.")


class PropertyOwnershipViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    organization_field = "property__organization"
    queryset = PropertyOwnership.objects.select_related(
        "property",
        "property__organization",
        "property_unit",
        "owner",
        "owner__managing_organization",
    ).filter(
        property__is_deleted=False,
        property__organization__is_active=True,
        property__organization__is_deleted=False,
        owner__is_deleted=False,
        owner__managing_organization__is_active=True,
        owner__managing_organization__is_deleted=False,
    ).filter(
        Q(property_unit__isnull=True) | Q(property_unit__is_deleted=False)
    )
    serializer_class = PropertyOwnershipSerializer
    permission_classes = [CanManagePropertyOwners]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = [
        "property",
        "property_unit",
        "owner",
        "is_primary_owner",
    ]
    search_fields = [
        "property__property_reference",
        "property__property_name",
        "property_unit__unit_reference",
        "property_unit__unit_name",
        "owner__full_name_or_company_name",
    ]
    ordering_fields = [
        "ownership_start_date",
        "ownership_end_date",
        "ownership_percentage",
        "is_primary_owner",
        "created_at",
    ]
    ordering = ["-is_primary_owner", "owner__full_name_or_company_name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied("Select an organization using the X-Organization-ID header.")
            return queryset.filter(property__organization_id=organization_id)
        return self.get_organization_scoped_queryset(queryset)

    def get_active_organization(self):
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            organization = Organization.objects.filter(
                id=organization_id,
                is_active=True,
                is_deleted=False,
            ).first()
        else:
            membership = get_active_membership(self.request, self)
            organization = membership.organization if membership else None
        if not organization:
            raise PermissionDenied("An active organization membership is required.")
        return organization

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.user.is_authenticated:
            if self.request.user.is_superuser:
                context["active_organization"] = self.get_active_organization()
            else:
                membership = get_active_membership(self.request, self)
                if membership:
                    context["membership"] = membership
                    context["active_organization"] = membership.organization
        return context

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Property ownership records retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        ownership = self.get_object()
        return success_response(
            data=self.get_serializer(ownership).data,
            message="Property ownership record retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create property ownership record. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        ownership = serializer.save()
        return success_response(
            data=self.get_serializer(ownership).data,
            message="Property ownership record created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        ownership = self.get_object()
        serializer = self.get_serializer(ownership, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update property ownership record. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        ownership = serializer.save()
        return success_response(
            data=self.get_serializer(ownership).data,
            message="Property ownership record updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(
            data=None,
            message="Property ownership record deleted successfully.",
        )


class PropertyManagementAssignmentViewSet(
    OrganizationScopedQuerySetMixin,
    viewsets.ModelViewSet,
):
    organization_field = "managing_organization"
    queryset = PropertyManagementAssignment.objects.select_related(
        "property",
        "property__organization",
        "property_unit",
        "managing_organization",
    ).filter(
        property__is_deleted=False,
        property__organization__is_active=True,
        property__organization__is_deleted=False,
        managing_organization__is_active=True,
        managing_organization__is_deleted=False,
    ).filter(
        Q(property_unit__isnull=True) | Q(property_unit__is_deleted=False)
    )
    serializer_class = PropertyManagementAssignmentSerializer
    permission_classes = [CanManagePropertyOwners]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = [
        "property",
        "property_unit",
        "status",
        "management_fee_type",
    ]
    search_fields = [
        "property__property_reference",
        "property__property_name",
        "property_unit__unit_reference",
        "property_unit__unit_name",
    ]
    ordering_fields = [
        "management_start_date",
        "management_end_date",
        "management_fee_value",
        "status",
        "created_at",
    ]
    ordering = ["-management_start_date", "property__property_name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied("Select an organization using the X-Organization-ID header.")
            return queryset.filter(managing_organization_id=organization_id)
        return self.get_organization_scoped_queryset(queryset)

    def get_active_organization(self):
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            organization = Organization.objects.filter(
                id=organization_id,
                is_active=True,
                is_deleted=False,
            ).first()
        else:
            membership = get_active_membership(self.request, self)
            organization = membership.organization if membership else None
        if not organization:
            raise PermissionDenied("An active organization membership is required.")
        return organization

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.user.is_authenticated:
            context["active_organization"] = self.get_active_organization()
        return context

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Property management assignments retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        assignment = self.get_object()
        return success_response(
            data=self.get_serializer(assignment).data,
            message="Property management assignment retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message=(
                    "Failed to create property management assignment. "
                    "Please check the provided data."
                ),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        assignment = serializer.save(
            managing_organization=self.get_active_organization()
        )
        return success_response(
            data=self.get_serializer(assignment).data,
            message="Property management assignment created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        assignment = self.get_object()
        serializer = self.get_serializer(
            assignment,
            data=request.data,
            partial=partial,
        )
        if not serializer.is_valid():
            return error_response(
                message=(
                    "Failed to update property management assignment. "
                    "Please check the provided data."
                ),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        assignment = serializer.save()
        return success_response(
            data=self.get_serializer(assignment).data,
            message="Property management assignment updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(
            data=None,
            message="Property management assignment deleted successfully.",
        )
