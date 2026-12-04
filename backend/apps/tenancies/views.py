import mimetypes
from django.db import transaction
from django.http import FileResponse
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from common.pagination import StandardResultsSetPagination
from common.permissions import (
    OrganizationScopedQuerySetMixin,
    get_active_membership,
    get_active_organization_id,
)
from common.responses import error_response, success_response
from apps.organizations.models import Organization
from apps.organizations.roles import MembershipRole
from .models import Tenancy, TenancyDocument, TenancyEventType
from .serializers import (
    TenancyDocumentSerializer,
    TenancyEventSerializer,
    TenancySerializer,
)
from . import services


class CanManageTenancies(permissions.BasePermission):
    """Tenancy read/write role gate.

    Write access (create/update/delete) is restricted to organization
    administrators and property managers. Read access is extended to finance
    and estate officers so they can review lease terms tied to payments and
    operations. Platform superusers bypass membership checks.
    """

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
        allowed_roles = (
            self.read_roles
            if request.method in permissions.SAFE_METHODS
            else self.write_roles
        )
        return bool(membership and membership.role in allowed_roles)


class TenancyViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    """CRUD API for tenancy/lease records at /api/v1/tenancies/."""

    organization_field = "organization"
    queryset = Tenancy.objects.select_related(
        "organization",
        "property",
        "property_unit",
        "tenant",
        "created_by",
    ).filter(
        organization__is_active=True,
        organization__is_deleted=False,
        property__is_deleted=False,
        tenant__is_deleted=False,
    )
    serializer_class = TenancySerializer
    permission_classes = [CanManageTenancies]
    parser_classes = [JSONParser, FormParser, MultiPartParser]
    pagination_class = StandardResultsSetPagination
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = [
        "status",
        "tenancy_type",
        "payment_frequency",
        "tenant",
        "property",
        "property_unit",
        "allow_shared_occupancy",
    ]
    search_fields = [
        "agreement_reference",
        "tenant__tenant_reference",
        "tenant__first_name",
        "tenant__last_name",
        "property__property_name",
        "property__property_reference",
        "property_unit__unit_name",
        "property_unit__unit_reference",
    ]
    ordering_fields = [
        "agreement_reference",
        "start_date",
        "end_date",
        "rent_amount",
        "status",
        "created_at",
    ]
    ordering = ["-start_date", "agreement_reference"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied(
                    "Select an organization using the X-Organization-ID header."
                )
            return queryset.filter(organization_id=organization_id)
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
            return self.get_paginated_response(
                self.get_serializer(page, many=True).data
            )
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Tenancies retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        tenancy = self.get_object()
        return success_response(
            data=self.get_serializer(tenancy).data,
            message="Tenancy retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create tenancy. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        organization = self.get_active_organization()
        with transaction.atomic():
            tenancy = serializer.save(
                organization=organization,
                created_by=request.user,
            )
            services.record_event(
                tenancy,
                TenancyEventType.CREATED,
                actor=request.user,
                description="Tenancy created.",
            )
        return success_response(
            data=self.get_serializer(tenancy).data,
            message="Tenancy created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        tenancy = self.get_object()
        before = services.snapshot_tenancy_terms(tenancy)
        serializer = self.get_serializer(tenancy, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update tenancy. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            tenancy = serializer.save()
            services.record_terms_change(tenancy, before, actor=request.user)
        return success_response(
            data=self.get_serializer(tenancy).data,
            message="Tenancy updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(data=None, message="Tenancy deleted successfully.")

    # ------------------------------------------------------------------
    # Lifecycle transitions (server-validated via apps.tenancies.services)
    # ------------------------------------------------------------------
    def _run_transition(self, request, transition_fn, **kwargs):
        """Apply a lifecycle transition and return a standard envelope."""
        tenancy = self.get_object()
        kwargs.setdefault("actor", request.user)
        try:
            tenancy = transition_fn(tenancy, **kwargs)
        except services.TenancyTransitionError as exc:
            return error_response(
                message=exc.message,
                errors=exc.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=self.get_serializer(tenancy).data,
            message=f"Tenancy is now {tenancy.get_status_display()}.",
        )

    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request, *args, **kwargs):
        """DRAFT -> PENDING_APPROVAL."""
        return self._run_transition(request, services.submit_for_approval)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, *args, **kwargs):
        """PENDING_APPROVAL -> PENDING_ACTIVATION."""
        return self._run_transition(request, services.approve)

    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request, *args, **kwargs):
        """PENDING_ACTIVATION -> ACTIVE (validates rent + start date)."""
        return self._run_transition(request, services.activate)

    @action(detail=True, methods=["post"], url_path="terminate")
    def terminate(self, request, *args, **kwargs):
        """ACTIVE -> TERMINATED (requires a reason)."""
        return self._run_transition(
            request,
            services.terminate,
            reason=request.data.get("reason", ""),
            termination_date=request.data.get("termination_date"),
        )

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, *args, **kwargs):
        """DRAFT/PENDING -> CANCELLED (requires a reason)."""
        return self._run_transition(
            request,
            services.cancel,
            reason=request.data.get("reason", ""),
            termination_date=request.data.get("termination_date"),
        )

    @action(detail=True, methods=["post"], url_path="mark-expired")
    def mark_expired(self, request, *args, **kwargs):
        """ACTIVE -> EXPIRED (only once end date has passed)."""
        return self._run_transition(request, services.mark_expired)

    @action(
        detail=True,
        methods=["get"],
        url_path="transitions",
        url_name="transitions",
    )
    def transitions(self, request, *args, **kwargs):
        """Return the lifecycle transitions available for this tenancy."""
        tenancy = self.get_object()
        return success_response(
            data={"available": services.get_allowed_transitions(tenancy)},
            message="Available transitions retrieved successfully.",
        )

    @action(
        detail=True,
        methods=["get"],
        url_path="events",
        url_name="events",
    )
    def events(self, request, *args, **kwargs):
        """Return the immutable event history for this tenancy (P1-LEASE-04).

        The tenancy is already org-scoped via ``get_object()``, so its events
        are implicitly within the caller's active organization.
        """
        tenancy = self.get_object()
        events = tenancy.events.select_related("actor").all()
        page = self.paginate_queryset(events)
        if page is not None:
            return self.get_paginated_response(
                TenancyEventSerializer(page, many=True).data
            )
        return success_response(
            data=TenancyEventSerializer(events, many=True).data,
            message="Tenancy events retrieved successfully.",
        )

    @action(
        detail=True,
        methods=["get"],
        url_path="agreement-document",
        url_name="agreement-document",
    )
    def agreement_document(self, request, *args, **kwargs):
        """Stream the private tenancy agreement document to authorized users."""
        tenancy = self.get_object()
        if not tenancy.agreement_document:
            raise NotFound("This tenancy does not have an agreement document.")
        content_type = mimetypes.guess_type(tenancy.agreement_document.name)[0]
        response = FileResponse(
            tenancy.agreement_document.open("rb"),
            content_type=content_type or "application/octet-stream",
        )
        response["Content-Disposition"] = "inline"
        response["Cache-Control"] = "private, no-store"
        return response


class CanManageTenancyDocuments(permissions.BasePermission):
    """Tenancy documents are sensitive (ID documents, signed agreements).

    Read and write access are both restricted to organization administrators
    and property managers. Finance and estate officers do not receive document
    access by default — this keeps identity and agreement files strictly
    controlled. Platform superusers bypass membership checks.
    """

    allowed_roles = {
        MembershipRole.ORG_ADMIN,
        MembershipRole.PROPERTY_MANAGER,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        membership = get_active_membership(request, view)
        return bool(membership and membership.role in self.allowed_roles)


class TenancyDocumentViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    """CRUD + download API for private tenancy documents (P1-LEASE-05)."""

    organization_field = "organization"
    queryset = TenancyDocument.objects.select_related(
        "organization",
        "tenancy",
        "uploaded_by",
    ).filter(
        organization__is_active=True,
        organization__is_deleted=False,
        tenancy__is_deleted=False,
    )
    serializer_class = TenancyDocumentSerializer
    permission_classes = [CanManageTenancyDocuments]
    parser_classes = [JSONParser, FormParser, MultiPartParser]
    pagination_class = StandardResultsSetPagination
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["tenancy", "document_type"]
    search_fields = [
        "original_filename",
        "description",
        "tenancy__agreement_reference",
    ]
    ordering_fields = ["created_at", "original_filename", "document_type"]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied(
                    "Select an organization using the X-Organization-ID header."
                )
            return queryset.filter(organization_id=organization_id)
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
            return self.get_paginated_response(
                self.get_serializer(page, many=True).data
            )
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Tenancy documents retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        document = self.get_object()
        return success_response(
            data=self.get_serializer(document).data,
            message="Tenancy document retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to upload tenancy document. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        organization = self.get_active_organization()
        document = serializer.save(
            organization=organization,
            uploaded_by=request.user,
        )
        return success_response(
            data=self.get_serializer(document).data,
            message="Tenancy document uploaded successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        document = self.get_object()
        previous_file_name = document.file.name
        serializer = self.get_serializer(document, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update tenancy document. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        document = serializer.save()
        if document.file.name != previous_file_name:
            document.file.storage.delete(previous_file_name)
        return success_response(
            data=self.get_serializer(document).data,
            message="Tenancy document updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(data=None, message="Tenancy document deleted successfully.")

    @action(detail=True, methods=["get"], url_path="download", url_name="download")
    def download(self, request, *args, **kwargs):
        """Stream a private tenancy document to authorized users only."""
        document = self.get_object()
        extension = document.file.name.rsplit(".", 1)[-1].lower()
        content_type = {
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "png": "image/png",
            "webp": "image/webp",
            "pdf": "application/pdf",
        }.get(extension, "application/octet-stream")
        response = FileResponse(
            document.file.open("rb"),
            as_attachment=True,
            filename=document.original_filename,
            content_type=content_type,
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
