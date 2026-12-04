import logging
import mimetypes
from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import Prefetch
from django.http import FileResponse
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, serializers, status, viewsets
from rest_framework.views import APIView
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
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.tenancies.models import Tenancy, TenancyDocumentType
from .models import Occupant, Tenant
from .resident_dashboard import build_resident_dashboard_data
from .resident_documents import (
    build_resident_documents_data,
    get_resident_tenancy_document_queryset,
)
from .resident_payments import build_resident_payments_data
from .serializers import OccupantSerializer, TenantSerializer

User = get_user_model()
logger = logging.getLogger(__name__)


class CanManageTenants(permissions.BasePermission):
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


class IsTenantResident(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        membership = get_active_membership(request, view)
        return bool(membership and membership.role == MembershipRole.TENANT)


class ResidentContextView(APIView):
    permission_classes = [IsTenantResident]

    def get(self, request):
        membership = get_active_membership(request, self)
        tenants = Tenant.objects.filter(
            user=request.user,
            organization=membership.organization,
            is_deleted=False,
            organization__is_active=True,
            organization__is_deleted=False,
        ).select_related("organization")
        if not tenants.exists():
            raise PermissionDenied(
                "Your resident account is not linked to a tenant profile in this organization."
            )

        tenant_data = []
        for tenant in tenants:
            tenancies = Tenancy.objects.filter(
                tenant=tenant,
                organization=membership.organization,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
                property__is_deleted=False,
            ).select_related("property", "property_unit")
            tenant_data.append(
                {
                    "id": str(tenant.id),
                    "first_name": tenant.first_name,
                    "last_name": tenant.last_name,
                    "email": tenant.email,
                    "phone": tenant.phone,
                    "tenancies": [
                        {
                            "id": str(tenancy.id),
                            "agreement_reference": tenancy.agreement_reference,
                            "status": tenancy.status,
                            "status_display": tenancy.get_status_display(),
                            "tenancy_type": tenancy.tenancy_type,
                            "tenancy_type_display": tenancy.get_tenancy_type_display(),
                            "start_date": tenancy.start_date,
                            "end_date": tenancy.end_date,
                            "termination_date": tenancy.termination_date,
                            "rent_amount": tenancy.rent_amount,
                            "currency": tenancy.currency,
                            "payment_frequency": tenancy.payment_frequency,
                            "payment_frequency_display": (
                                tenancy.get_payment_frequency_display()
                            ),
                            "payment_due_day": tenancy.payment_due_day,
                            "security_deposit": tenancy.security_deposit,
                            "has_agreement_document": bool(
                                tenancy.agreement_document
                            ),
                            "property_name": tenancy.property.property_name,
                            "property_reference": tenancy.property.property_reference,
                            "property_address": tenancy.property.address,
                            "property_city": tenancy.property.city,
                            "property_region": tenancy.property.region,
                            "property_country": tenancy.property.country,
                            "property_unit_reference": (
                                tenancy.property_unit.unit_reference
                                if tenancy.property_unit
                                else None
                            ),
                            "property_unit_name": (
                                tenancy.property_unit.unit_name
                                if tenancy.property_unit
                                else None
                            ),
                        }
                        for tenancy in tenancies
                    ],
                }
            )

        return success_response(
            data={
                "organization_id": str(membership.organization_id),
                "organization_name": membership.organization.name,
                "tenants": tenant_data,
            },
            message="Resident profile retrieved successfully.",
        )


class ResidentDashboardView(APIView):
    permission_classes = [IsTenantResident]

    def get(self, request):
        membership = get_active_membership(request, self)
        data = build_resident_dashboard_data(request.user, membership.organization)
        return success_response(
            data=data,
            message="Resident dashboard retrieved successfully.",
        )


class ResidentPaymentsQuerySerializer(serializers.Serializer):
    charges_page = serializers.IntegerField(min_value=1, default=1)
    payments_page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)


class ResidentPaymentsView(APIView):
    permission_classes = [IsTenantResident]

    def get(self, request):
        membership = get_active_membership(request, self)
        query_serializer = ResidentPaymentsQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        data = build_resident_payments_data(
            request.user,
            membership.organization,
            **query_serializer.validated_data,
        )
        return success_response(
            data=data,
            message="Resident payment records retrieved successfully.",
        )


class ResidentDocumentsView(APIView):
    permission_classes = [IsTenantResident]

    def get(self, request):
        membership = get_active_membership(request, self)
        data = build_resident_documents_data(
            request.user,
            membership.organization,
        )
        return success_response(
            data=data,
            message="Resident documents retrieved successfully.",
        )


class ResidentDocumentDownloadView(APIView):
    permission_classes = [IsTenantResident]

    def get(self, request, document_id):
        membership = get_active_membership(request, self)
        document = get_resident_tenancy_document_queryset(
            request.user,
            membership.organization,
        ).filter(id=document_id).first()
        if not document:
            raise NotFound("The requested resident document was not found.")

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


class ResidentAgreementDocumentView(APIView):
    permission_classes = [IsTenantResident]

    def get(self, request, tenancy_id):
        membership = get_active_membership(request, self)
        tenancy = Tenancy.objects.filter(
            id=tenancy_id,
            organization=membership.organization,
            organization__is_active=True,
            organization__is_deleted=False,
            tenant__user=request.user,
            tenant__organization=membership.organization,
            tenant__is_deleted=False,
            is_deleted=False,
            property__is_deleted=False,
        ).first()
        if not tenancy:
            raise NotFound("The requested tenancy was not found.")
        if not tenancy.agreement_document:
            raise NotFound("This tenancy does not have an agreement document.")

        content_type = mimetypes.guess_type(tenancy.agreement_document.name)[0]
        response = FileResponse(
            tenancy.agreement_document.open("rb"),
            content_type=content_type or "application/octet-stream",
        )
        response["Content-Disposition"] = "inline"
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class TenantViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    organization_field = "organization"
    queryset = Tenant.objects.select_related("organization", "user").prefetch_related(
        Prefetch(
            "user__memberships",
            queryset=OrganizationMembership.objects.filter(
                role=MembershipRole.TENANT,
                is_deleted=False,
            ),
            to_attr="tenant_memberships",
        )
    ).filter(
        organization__is_active=True,
        organization__is_deleted=False,
    )
    serializer_class = TenantSerializer
    permission_classes = [CanManageTenants]
    parser_classes = [JSONParser, FormParser, MultiPartParser]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status"]
    search_fields = [
        "tenant_reference",
        "first_name",
        "last_name",
        "email",
        "phone",
    ]
    ordering_fields = ["tenant_reference", "first_name", "last_name", "status", "created_at"]
    ordering = ["last_name", "first_name"]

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
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Tenants retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        tenant = self.get_object()
        return success_response(
            data=self.get_serializer(tenant).data,
            message="Tenant retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create tenant. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        tenant = serializer.save(organization=self.get_active_organization())
        return success_response(
            data=self.get_serializer(tenant).data,
            message="Tenant created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        tenant = self.get_object()
        serializer = self.get_serializer(tenant, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update tenant. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        tenant = serializer.save()
        return success_response(
            data=self.get_serializer(tenant).data,
            message="Tenant updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(data=None, message="Tenant deleted successfully.")

    @action(detail=True, methods=["post"], url_path="invite", url_name="invite")
    def invite(self, request, *args, **kwargs):
        tenant = self.get_object()
        if not tenant.email:
            return error_response(
                message="Add an email address to the tenant profile before sending an invitation.",
                errors={"email": "An email address is required."},
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            tenant = Tenant.objects.select_for_update().get(pk=tenant.pk)
            membership = None

            if tenant.user_id:
                membership = OrganizationMembership.objects.filter(
                    organization=tenant.organization,
                    user=tenant.user,
                    role=MembershipRole.TENANT,
                    status=MembershipStatus.PENDING,
                    is_deleted=False,
                ).first()
                if tenant.user.is_active or not membership:
                    return error_response(
                        message="This tenant already has a linked account and cannot receive a new activation invitation.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
                if tenant.user.email.casefold() != tenant.email.strip().casefold():
                    return error_response(
                        message="The tenant profile email does not match the pending account email.",
                        errors={"email": "Update the tenant email to match the pending account."},
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
                user = tenant.user
                user.set_unusable_password()
                user.save(update_fields=["password", "updated_at"])
            else:
                email = tenant.email.strip().lower()
                if User.objects.filter(email__iexact=email).exists():
                    return error_response(
                        message="An account already uses this email. Link the existing account instead of creating a new one.",
                        errors={"email": "This email address is already registered."},
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )

                user = User.objects.create_user(
                    email=email,
                    password=None,
                    first_name=tenant.first_name,
                    last_name=tenant.last_name,
                    phone_number=tenant.phone,
                    is_active=False,
                    is_email_verified=False,
                )
                membership = OrganizationMembership.objects.create(
                    organization=tenant.organization,
                    user=user,
                    role=MembershipRole.TENANT,
                    status=MembershipStatus.PENDING,
                    is_default=True,
                )
                tenant.user = user
                tenant.save(update_fields=["user", "updated_at"])

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        membership_uid = urlsafe_base64_encode(force_bytes(membership.pk))
        activation_url = (
            f"{settings.RESIDENT_PORTAL_URL.rstrip('/')}/activate-account"
            f"?uid={uid}&membership={membership_uid}"
            f"&token={default_token_generator.make_token(user)}"
        )
        context = {
            "user": user,
            "organization": tenant.organization,
            "activation_url": activation_url,
        }
        email = EmailMultiAlternatives(
            subject=f"Activate your resident account — {tenant.organization.name}",
            body=render_to_string("emails/tenant_invitation.txt", context),
            from_email=getattr(
                settings,
                "DEFAULT_FROM_EMAIL",
                "BSK City <noreply@bskcity.com>",
            ),
            to=[user.email],
        )
        email.attach_alternative(
            render_to_string("emails/tenant_invitation.html", context),
            "text/html",
        )
        try:
            sent_count = email.send(fail_silently=False)
        except (OSError, SMTPException):
            logger.exception("Could not send resident invitation for tenant %s.", tenant.pk)
            return error_response(
                message="The resident account is ready, but the invitation email could not be sent. Please retry.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if sent_count != 1:
            logger.error("Resident invitation email was not sent for tenant %s.", tenant.pk)
            return error_response(
                message="The resident account is ready, but the invitation email could not be sent. Please retry.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return success_response(
            data=self.get_serializer(tenant).data,
            message="Resident account invitation sent.",
            status_code=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["get"], url_path="tenancies", url_name="tenancies")
    def tenancies(self, request, *args, **kwargs):
        tenant = self.get_object()
        tenancies = Tenancy.objects.filter(
            tenant=tenant,
            organization=tenant.organization,
            is_deleted=False,
            organization__is_active=True,
            organization__is_deleted=False,
            property__is_deleted=False,
        ).select_related("property", "property_unit")
        data = [
            {
                "id": tenancy.id,
                "agreement_reference": tenancy.agreement_reference,
                "property_name": tenancy.property.property_name,
                "property_reference": tenancy.property.property_reference,
                "property_unit_name": (
                    tenancy.property_unit.unit_name if tenancy.property_unit else None
                ),
                "status": tenancy.status,
                "start_date": tenancy.start_date,
                "end_date": tenancy.end_date,
            }
            for tenancy in tenancies
        ]
        return success_response(
            data=data,
            message="Tenant tenancies retrieved successfully.",
        )

    @action(detail=True, methods=["get"], url_path="photo", url_name="photo")
    def photo(self, request, *args, **kwargs):
        tenant = self.get_object()
        if not tenant.profile_photo:
            from rest_framework.exceptions import NotFound
            raise NotFound("This tenant does not have a profile photo.")
        content_type = mimetypes.guess_type(tenant.profile_photo.name)[0]
        response = FileResponse(
            tenant.profile_photo.open("rb"),
            content_type=content_type or "application/octet-stream",
        )
        response["Content-Disposition"] = "inline"
        response["Cache-Control"] = "private, no-store"
        return response


class OccupantViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    organization_field = "tenancy__organization"
    queryset = Occupant.objects.select_related(
        "tenancy",
        "tenancy__organization",
        "tenancy__tenant",
        "tenancy__property",
        "tenancy__property_unit",
    ).filter(
        tenancy__is_deleted=False,
        tenancy__organization__is_active=True,
        tenancy__organization__is_deleted=False,
        tenancy__tenant__is_deleted=False,
        tenancy__property__is_deleted=False,
    )
    serializer_class = OccupantSerializer
    permission_classes = [CanManageTenants]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = [
        "tenancy",
        "tenancy__tenant",
        "is_primary_contact",
        "is_authorized_occupant",
    ]
    search_fields = [
        "full_name",
        "relationship",
        "contact_number",
        "tenancy__agreement_reference",
        "tenancy__tenant__first_name",
        "tenancy__tenant__last_name",
        "tenancy__property__property_name",
    ]
    ordering_fields = ["full_name", "relationship", "created_at"]
    ordering = ["full_name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied(
                    "Select an organization using the X-Organization-ID header."
                )
            return queryset.filter(tenancy__organization_id=organization_id)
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
            message="Occupants retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        occupant = self.get_object()
        return success_response(
            data=self.get_serializer(occupant).data,
            message="Occupant retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create occupant. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        occupant = serializer.save()
        return success_response(
            data=self.get_serializer(occupant).data,
            message="Occupant created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        occupant = self.get_object()
        serializer = self.get_serializer(occupant, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update occupant. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        occupant = serializer.save()
        return success_response(
            data=self.get_serializer(occupant).data,
            message="Occupant updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(data=None, message="Occupant deleted successfully.")
