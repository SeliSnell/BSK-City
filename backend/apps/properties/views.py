from django.db.models import Q
from django.http import FileResponse
from rest_framework import filters, permissions, status, viewsets
from rest_framework.decorators import action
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
from .models import Building, Estate, Property, PropertyFile, PropertyFileType, PropertyUnit
from .serializers import (
    BuildingSerializer,
    EstateSerializer,
    PropertySerializer,
    PropertyUnitSerializer,
)
from .property_file_serializers import PropertyFileSerializer


class CanManageEstates(permissions.BasePermission):
    """Allow estate reads to organization members and writes to managers/admins."""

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
        if not membership:
            return False
        allowed_roles = self.read_roles if request.method in permissions.SAFE_METHODS else self.write_roles
        return membership.role in allowed_roles


class EstateViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    queryset = Estate.objects.select_related("organization").all()
    serializer_class = EstateSerializer
    permission_classes = [CanManageEstates]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["estate_type", "status", "region", "city", "country"]
    search_fields = ["name", "reference_code", "location", "region", "city"]
    ordering_fields = ["name", "reference_code", "created_at", "updated_at", "status"]
    ordering = ["name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            return queryset
        return self.get_organization_scoped_queryset(queryset)

    def get_active_organization(self):
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied("Select an organization using the X-Organization-ID header.")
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
                    context["organization"] = Organization.objects.filter(
                        id=organization_id,
                        is_active=True,
                        is_deleted=False,
                    ).first()
            else:
                membership = get_active_membership(self.request, self)
                if membership:
                    context["organization"] = membership.organization
        return context

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Estates retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        estate = self.get_object()
        return success_response(
            data=self.get_serializer(estate).data,
            message="Estate retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create estate. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        estate = serializer.save(organization=self.get_active_organization())
        return success_response(
            data=self.get_serializer(estate).data,
            message="Estate created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        estate = self.get_object()
        serializer = self.get_serializer(estate, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update estate. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        estate = serializer.save()
        return success_response(
            data=self.get_serializer(estate).data,
            message="Estate updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(
            data=None,
            message="Estate deleted successfully.",
            status_code=status.HTTP_200_OK,
        )


class BuildingViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    organization_field = "estate__organization"
    queryset = Building.objects.select_related("estate", "estate__organization").filter(
        estate__is_deleted=False,
        estate__organization__is_deleted=False,
        estate__organization__is_active=True,
    )
    serializer_class = BuildingSerializer
    permission_classes = [CanManageEstates]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["estate", "building_type", "status"]
    search_fields = ["name", "building_code", "estate__name", "address"]
    ordering_fields = ["name", "building_code", "number_of_floors", "created_at", "status"]
    ordering = ["estate__name", "name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            return queryset
        return self.get_organization_scoped_queryset(queryset)

    def get_active_organization(self):
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied("Select an organization using the X-Organization-ID header.")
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
                    context["organization"] = Organization.objects.filter(
                        id=organization_id,
                        is_active=True,
                        is_deleted=False,
                    ).first()
            else:
                membership = get_active_membership(self.request, self)
                if membership:
                    context["organization"] = membership.organization
        return context

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Buildings retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        building = self.get_object()
        return success_response(
            data=self.get_serializer(building).data,
            message="Building retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        self.get_active_organization()
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create building. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        building = serializer.save()
        return success_response(
            data=self.get_serializer(building).data,
            message="Building created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        building = self.get_object()
        serializer = self.get_serializer(building, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update building. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        building = serializer.save()
        return success_response(
            data=self.get_serializer(building).data,
            message="Building updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(data=None, message="Building deleted successfully.")


class PropertyViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    queryset = Property.objects.select_related(
        "organization", "estate", "building", "building__estate"
    ).filter(
        organization__is_active=True,
        organization__is_deleted=False,
    ).filter(
        Q(estate__isnull=True) | Q(estate__is_deleted=False),
        Q(building__isnull=True) | Q(building__is_deleted=False),
        Q(building__isnull=True) | Q(building__estate__is_deleted=False),
    )
    serializer_class = PropertySerializer
    permission_classes = [CanManageEstates]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = [
        "estate",
        "building",
        "property_type",
        "status",
        "listing_status",
        "occupancy_status",
        "region",
        "city",
        "country",
    ]
    search_fields = ["property_reference", "property_name", "address", "region", "city"]
    ordering_fields = [
        "property_reference",
        "property_name",
        "property_type",
        "created_at",
        "status",
        "occupancy_status",
    ]
    ordering = ["property_name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            return queryset
        return self.get_organization_scoped_queryset(queryset)

    def get_active_organization(self):
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied("Select an organization using the X-Organization-ID header.")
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
                    organization = Organization.objects.filter(
                        id=organization_id,
                        is_active=True,
                        is_deleted=False,
                    ).first()
                    if organization:
                        context["organization"] = organization
            else:
                membership = get_active_membership(self.request, self)
                if membership:
                    context["organization"] = membership.organization
        return context

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Properties retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        property_record = self.get_object()
        return success_response(
            data=self.get_serializer(property_record).data,
            message="Property retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        organization = self.get_active_organization()
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create property. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        property_record = serializer.save(organization=organization)
        return success_response(
            data=self.get_serializer(property_record).data,
            message="Property created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        property_record = self.get_object()
        serializer = self.get_serializer(property_record, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update property. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        property_record = serializer.save()
        return success_response(
            data=self.get_serializer(property_record).data,
            message="Property updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(data=None, message="Property deleted successfully.")


class PropertyUnitViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    organization_field = "property__organization"
    queryset = PropertyUnit.objects.select_related(
        "property",
        "property__organization",
    ).filter(
        property__is_deleted=False,
        property__organization__is_active=True,
        property__organization__is_deleted=False,
    )
    serializer_class = PropertyUnitSerializer
    permission_classes = [CanManageEstates]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["property", "unit_type", "floor", "occupancy_status"]
    search_fields = [
        "unit_reference",
        "unit_name",
        "property__property_reference",
        "property__property_name",
    ]
    ordering_fields = [
        "unit_reference",
        "unit_name",
        "unit_type",
        "floor",
        "size",
        "occupancy_status",
        "created_at",
    ]
    ordering = ["property__property_name", "unit_reference"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            return queryset
        return self.get_organization_scoped_queryset(queryset)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.user.is_authenticated:
            if self.request.user.is_superuser:
                organization_id = get_active_organization_id(self.request, self)
                if organization_id:
                    organization = Organization.objects.filter(
                        id=organization_id,
                        is_active=True,
                        is_deleted=False,
                    ).first()
                    if organization:
                        context["organization"] = organization
            else:
                membership = get_active_membership(self.request, self)
                if membership:
                    context["organization"] = membership.organization
        return context

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Property units retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        unit = self.get_object()
        return success_response(
            data=self.get_serializer(unit).data,
            message="Property unit retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create property unit. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        unit = serializer.save()
        return success_response(
            data=self.get_serializer(unit).data,
            message="Property unit created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        unit = self.get_object()
        serializer = self.get_serializer(unit, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update property unit. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        unit = serializer.save()
        return success_response(
            data=self.get_serializer(unit).data,
            message="Property unit updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(data=None, message="Property unit deleted successfully.")


class PropertyFileViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    organization_field = "property__organization"
    queryset = PropertyFile.objects.select_related(
        "property",
        "property__organization",
    ).filter(
        property__is_deleted=False,
        property__organization__is_active=True,
        property__organization__is_deleted=False,
    )
    serializer_class = PropertyFileSerializer
    permission_classes = [CanManageEstates]
    pagination_class = StandardResultsSetPagination
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["property", "file_type"]
    search_fields = [
        "original_filename",
        "description",
        "property__property_reference",
        "property__property_name",
    ]
    ordering_fields = ["created_at", "original_filename", "file_type"]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            return queryset
        return self.get_organization_scoped_queryset(queryset)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.user.is_authenticated:
            if self.request.user.is_superuser:
                organization_id = get_active_organization_id(self.request, self)
                if organization_id:
                    organization = Organization.objects.filter(
                        id=organization_id,
                        is_active=True,
                        is_deleted=False,
                    ).first()
                    if organization:
                        context["organization"] = organization
            else:
                membership = get_active_membership(self.request, self)
                if membership:
                    context["organization"] = membership.organization
        return context

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Property files retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        property_file = self.get_object()
        return success_response(
            data=self.get_serializer(property_file).data,
            message="Property file retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to upload property file. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        property_file = serializer.save()
        return success_response(
            data=self.get_serializer(property_file).data,
            message="Property file uploaded successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        property_file = self.get_object()
        previous_file_name = property_file.file.name
        serializer = self.get_serializer(
            property_file,
            data=request.data,
            partial=partial,
        )
        if not serializer.is_valid():
            return error_response(
                message="Failed to update property file. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        property_file = serializer.save()
        if property_file.file.name != previous_file_name:
            property_file.file.storage.delete(previous_file_name)
        return success_response(
            data=self.get_serializer(property_file).data,
            message="Property file updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(data=None, message="Property file deleted successfully.")

    @action(detail=True, methods=["get"])
    def download(self, request, *args, **kwargs):
        property_file = self.get_object()
        extension = property_file.file.name.rsplit(".", 1)[-1].lower()
        content_type = {
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "png": "image/png",
            "webp": "image/webp",
            "pdf": "application/pdf",
        }.get(extension, "application/octet-stream")
        inline_photo = (
            property_file.file_type == PropertyFileType.PHOTO
            and request.query_params.get("inline") == "true"
        )
        response = FileResponse(
            property_file.file.open("rb"),
            as_attachment=not inline_photo,
            filename=property_file.original_filename,
            content_type=content_type,
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
