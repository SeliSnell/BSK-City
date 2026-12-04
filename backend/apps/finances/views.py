from django.core.exceptions import ValidationError as DjangoValidationError
from django_filters.rest_framework import DjangoFilterBackend
from django.http import FileResponse
from rest_framework import filters, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied

from apps.organizations.models import Organization
from apps.organizations.roles import MembershipRole
from common.pagination import StandardResultsSetPagination
from common.permissions import (
    OrganizationScopedQuerySetMixin,
    get_active_membership,
    get_active_organization_id,
)
from common.responses import error_response, success_response
from .models import Charge, Payment, PaymentAllocation, PaymentReceipt
from .serializers import (
    ChargeSerializer,
    ChargeBalanceSerializer,
    PaymentAllocationSerializer,
    PaymentReceiptRequestSerializer,
    PaymentReceiptSerializer,
    PaymentReversalRequestSerializer,
    PaymentReversalSerializer,
    PaymentSerializer,
    TenantBalanceSerializer,
    TenancyBalanceSerializer,
)
from .balances import (
    get_charge_balance_queryset,
    get_tenant_balance_rows,
    get_tenancy_balance_rows,
)
from .services import (
    PaymentAllocationError,
    PaymentReversalError,
    allocate_payment,
    reverse_payment,
)
from .receipt_service import PaymentReceiptError, generate_receipt_pdf, issue_payment_receipt


class CanManageFinancialRecords(permissions.BasePermission):
    """Financial records are visible to organization admins and finance officers."""

    allowed_roles = {
        MembershipRole.ORG_ADMIN,
        MembershipRole.FINANCE_OFFICER,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        membership = get_active_membership(request, view)
        return bool(membership and membership.role in self.allowed_roles)


class ChargeViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    """Organization-scoped CRUD API for charges at /api/v1/charges/."""

    organization_field = "organization"
    queryset = Charge.objects.select_related(
        "organization",
        "tenancy",
        "tenancy__tenant",
        "tenancy__property",
        "created_by",
    ).filter(
        organization__is_active=True,
        organization__is_deleted=False,
        tenancy__is_deleted=False,
        tenancy__tenant__is_deleted=False,
        tenancy__property__is_deleted=False,
    )
    serializer_class = ChargeSerializer
    permission_classes = [CanManageFinancialRecords]
    pagination_class = StandardResultsSetPagination
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = [
        "tenancy",
        "charge_type",
        "due_date",
        "billing_period_start",
        "billing_period_end",
    ]
    search_fields = [
        "tenancy__agreement_reference",
        "tenancy__tenant__tenant_reference",
        "tenancy__tenant__first_name",
        "tenancy__tenant__last_name",
        "tenancy__property__property_reference",
        "tenancy__property__property_name",
        "description",
    ]
    ordering_fields = [
        "due_date",
        "amount",
        "charge_type",
        "billing_period_start",
        "created_at",
    ]
    ordering = ["due_date", "created_at"]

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
            context["active_organization"] = self.get_active_organization()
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
            message="Charges retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        charge = self.get_object()
        return success_response(
            data=self.get_serializer(charge).data,
            message="Charge retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create charge. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        charge = serializer.save(
            organization=self.get_active_organization(),
            created_by=request.user,
        )
        return success_response(
            data=self.get_serializer(charge).data,
            message="Charge created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        charge = self.get_object()
        serializer = self.get_serializer(charge, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                message="Failed to update charge. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        charge = serializer.save()
        return success_response(
            data=self.get_serializer(charge).data,
            message="Charge updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        charge = self.get_object()
        try:
            charge.delete()
        except DjangoValidationError as exc:
            return error_response(
                message="A charge with payment allocations cannot be deleted.",
                errors=exc.message_dict,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data=None, message="Charge deleted successfully.")


class PaymentViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    """Create and read payment records at /api/v1/payments/."""

    organization_field = "organization"
    queryset = Payment.objects.select_related(
        "organization",
        "tenant",
        "tenancy",
        "tenancy__property",
        "recorded_by",
        "reversal",
        "reversal__reversed_by",
    ).filter(
        organization__is_active=True,
        organization__is_deleted=False,
        tenant__is_deleted=False,
        tenancy__is_deleted=False,
        tenancy__property__is_deleted=False,
    )
    serializer_class = PaymentSerializer
    permission_classes = [CanManageFinancialRecords]
    http_method_names = ["get", "post", "head", "options"]
    pagination_class = StandardResultsSetPagination
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = [
        "tenancy",
        "tenant",
        "payment_method",
        "payment_status",
        "payment_date",
    ]
    search_fields = [
        "payment_reference",
        "transaction_reference",
        "tenancy__agreement_reference",
        "tenant__tenant_reference",
        "tenant__first_name",
        "tenant__last_name",
    ]
    ordering_fields = [
        "payment_date",
        "amount",
        "payment_method",
        "created_at",
    ]
    ordering = ["-payment_date", "-created_at"]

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
            context["active_organization"] = self.get_active_organization()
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
            message="Payments retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        payment = self.get_object()
        return success_response(
            data=self.get_serializer(payment).data,
            message="Payment retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to record payment. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        payment = serializer.save(
            organization=self.get_active_organization(),
            tenant=serializer.validated_data["tenancy"].tenant,
            recorded_by=request.user,
        )
        return success_response(
            data=self.get_serializer(payment).data,
            message="Payment recorded successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="reverse")
    def reverse(self, request, *args, **kwargs):
        payment = self.get_object()
        serializer = PaymentReversalRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="A reason is required to reverse a payment.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            reversal = reverse_payment(
                organization_id=payment.organization_id,
                payment_id=payment.id,
                reason=serializer.validated_data["reason"],
                reversed_by=request.user,
            )
        except PaymentReversalError as exc:
            return error_response(
                message=exc.message,
                errors=exc.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=PaymentReversalSerializer(reversal).data,
            message="Payment reversed successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class PaymentAllocationViewSet(
    OrganizationScopedQuerySetMixin,
    viewsets.ModelViewSet,
):
    """Create and read payment allocations at /api/v1/payment-allocations/."""

    organization_field = "organization"
    queryset = PaymentAllocation.objects.select_related(
        "organization",
        "payment",
        "payment__tenant",
        "payment__tenancy",
        "charge",
        "created_by",
    ).filter(
        organization__is_active=True,
        organization__is_deleted=False,
        payment__tenancy__is_deleted=False,
        charge__is_deleted=False,
        charge__tenancy__is_deleted=False,
    )
    serializer_class = PaymentAllocationSerializer
    permission_classes = [CanManageFinancialRecords]
    http_method_names = ["get", "post", "head", "options"]
    pagination_class = StandardResultsSetPagination
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["payment", "charge"]
    search_fields = [
        "payment__payment_reference",
        "payment__transaction_reference",
        "charge__description",
        "payment__tenancy__agreement_reference",
        "payment__tenant__tenant_reference",
    ]
    ordering_fields = ["allocated_amount", "created_at"]
    ordering = ["created_at"]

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
            context["active_organization"] = self.get_active_organization()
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
            message="Payment allocations retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        allocation = self.get_object()
        return success_response(
            data=self.get_serializer(allocation).data,
            message="Payment allocation retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message=(
                    "Failed to allocate payment. Please check the provided data."
                ),
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        organization = self.get_active_organization()
        try:
            allocation = allocate_payment(
                organization_id=organization.id,
                payment_id=serializer.validated_data["payment"].id,
                charge_id=serializer.validated_data["charge"].id,
                amount=serializer.validated_data["allocated_amount"],
                created_by=request.user,
            )
        except PaymentAllocationError as exc:
            return error_response(
                message=exc.message,
                errors=exc.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=self.get_serializer(allocation).data,
            message="Payment allocated successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class BalanceViewSet(viewsets.GenericViewSet):
    """Read-only charge, tenancy, and tenant balance summaries."""

    permission_classes = [CanManageFinancialRecords]
    pagination_class = StandardResultsSetPagination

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

    def _list_response(self, records, serializer_class, message):
        page = self.paginate_queryset(records)
        if page is not None:
            data = serializer_class(
                page,
                many=True,
                context=self.get_serializer_context(),
            ).data
            return self.get_paginated_response(data)
        data = serializer_class(
            records,
            many=True,
            context=self.get_serializer_context(),
        ).data
        return success_response(data=data, message=message)

    @action(detail=False, methods=["get"], url_path="charges")
    def charges(self, request, *args, **kwargs):
        organization = self.get_active_organization()
        charges = get_charge_balance_queryset(organization.id)
        if request.query_params.get("charge"):
            charges = charges.filter(pk=request.query_params["charge"])
        if request.query_params.get("tenancy"):
            charges = charges.filter(tenancy_id=request.query_params["tenancy"])
        if request.query_params.get("tenant"):
            charges = charges.filter(
                tenancy__tenant_id=request.query_params["tenant"]
            )
        return self._list_response(
            charges,
            ChargeBalanceSerializer,
            "Charge balances retrieved successfully.",
        )

    @action(detail=False, methods=["get"], url_path="tenancies")
    def tenancies(self, request, *args, **kwargs):
        organization = self.get_active_organization()
        rows = get_tenancy_balance_rows(
            organization.id,
            tenancy_id=request.query_params.get("tenancy"),
            tenant_id=request.query_params.get("tenant"),
        )
        return self._list_response(
            rows,
            TenancyBalanceSerializer,
            "Tenancy balances retrieved successfully.",
        )

    @action(detail=False, methods=["get"], url_path="tenants")
    def tenants(self, request, *args, **kwargs):
        organization = self.get_active_organization()
        rows = get_tenant_balance_rows(
            organization.id,
            tenant_id=request.query_params.get("tenant"),
        )
        return self._list_response(
            rows,
            TenantBalanceSerializer,
            "Tenant balances retrieved successfully.",
        )


class CanAccessReceipts(permissions.BasePermission):
    read_roles = {
        MembershipRole.ORG_ADMIN,
        MembershipRole.FINANCE_OFFICER,
        MembershipRole.TENANT,
    }
    issue_roles = {
        MembershipRole.ORG_ADMIN,
        MembershipRole.FINANCE_OFFICER,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        membership = get_active_membership(request, view)
        if not membership:
            return False
        allowed_roles = (
            self.read_roles
            if request.method in permissions.SAFE_METHODS
            else self.issue_roles
        )
        return membership.role in allowed_roles


class PaymentReceiptViewSet(
    OrganizationScopedQuerySetMixin,
    viewsets.GenericViewSet,
):
    """Issue, view, and download organization-scoped payment receipts."""

    organization_field = "organization"
    queryset = PaymentReceipt.objects.select_related(
        "organization",
        "payment",
        "payment__tenant",
        "payment__tenancy",
        "payment__tenancy__property",
        "issued_by",
    ).filter(
        organization__is_active=True,
        organization__is_deleted=False,
        payment__tenant__is_deleted=False,
        payment__tenancy__is_deleted=False,
        payment__tenancy__property__is_deleted=False,
    )
    serializer_class = PaymentReceiptSerializer
    permission_classes = [CanAccessReceipts]
    http_method_names = ["get", "post", "head", "options"]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["payment"]
    ordering_fields = ["receipt_number", "issued_at", "created_at"]
    ordering = ["-issued_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied(
                    "Select an organization using the X-Organization-ID header."
                )
            return queryset.filter(organization_id=organization_id)
        membership = get_active_membership(self.request, self)
        if not membership:
            return queryset.none()
        queryset = queryset.filter(organization_id=membership.organization_id)
        if membership.role == MembershipRole.TENANT:
            return queryset.filter(
                payment__tenant__user_id=self.request.user.id,
            )
        return queryset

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

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(
                self.get_serializer(page, many=True).data
            )
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Receipts retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        receipt = self.get_object()
        return success_response(
            data=self.get_serializer(receipt).data,
            message="Receipt retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        organization = self.get_active_organization()
        serializer = PaymentReceiptRequestSerializer(
            data=request.data,
            context={"active_organization": organization},
        )
        if not serializer.is_valid():
            return error_response(
                message="Failed to issue receipt. Check the payment and try again.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            receipt, created = issue_payment_receipt(
                organization_id=organization.id,
                payment_id=serializer.validated_data["payment"].id,
                issued_by=request.user,
            )
        except PaymentReceiptError as exc:
            return error_response(
                message=exc.message,
                errors=exc.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=self.get_serializer(receipt).data,
            message=(
                "Receipt issued successfully."
                if created
                else "Receipt already issued for this payment."
            ),
            status_code=(
                status.HTTP_201_CREATED if created else status.HTTP_200_OK
            ),
        )

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, *args, **kwargs):
        receipt = self.get_object()
        pdf = generate_receipt_pdf(receipt)
        response = FileResponse(
            pdf,
            content_type="application/pdf",
            as_attachment=True,
            filename=f"{receipt.receipt_number}.pdf",
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
