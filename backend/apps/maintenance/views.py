from django.db import transaction
from django.db.models import Prefetch, Q, Sum
from django.http import FileResponse
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.views import APIView

from apps.communications.models import NotificationCategory
from apps.communications.notification_service import create_notification
from apps.organizations.models import Organization
from apps.organizations.roles import MembershipRole
from apps.organizations.roles import MembershipStatus
from apps.organizations.models import OrganizationMembership
from apps.properties.models import Property
from apps.tenants.views import IsTenantResident
from common.pagination import StandardResultsSetPagination
from common.permissions import (
    OrganizationScopedQuerySetMixin,
    get_active_membership,
    get_active_organization_id,
)
from common.responses import error_response, success_response

from .models import (
    Contractor,
    ContractorStatus,
    MaintenanceRequest,
    MaintenanceRequestCategory,
    MaintenanceRequestStatus,
    MaintenanceRequestUpdate,
    MaintenanceRequestUpdateAuthorType,
    WorkOrder,
    WorkOrderCost,
    WorkOrderCostCategory,
    WorkOrderPhoto,
    WorkOrderStatus,
    WorkOrderUpdate,
)
from .serializers import (
    ContractorSerializer,
    ManagementMaintenanceRequestUpdateSerializer,
    MaintenanceRequestUpdateSerializer,
    ResidentMaintenanceFeedbackSerializer,
    ResidentMaintenanceRequestSerializer,
    WorkOrderCreateSerializer,
    WorkOrderSerializer,
    WorkOrderUpdateSerializer,
    WorkOrderAssignmentSerializer,
    WorkOrderAssigneeSerializer,
    WorkOrderStatusUpdateSerializer,
    WorkOrderCostCreateSerializer,
    WorkOrderCostSerializer,
    PropertyMaintenanceHistorySerializer,
    WorkOrderPhotoCreateSerializer,
    WorkOrderPhotoSerializer,
)


MANAGEMENT_STATUS_TRANSITIONS = {
    MaintenanceRequestStatus.SUBMITTED: {
        MaintenanceRequestStatus.UNDER_REVIEW,
        MaintenanceRequestStatus.REJECTED,
    },
    MaintenanceRequestStatus.UNDER_REVIEW: {
        MaintenanceRequestStatus.APPROVED,
        MaintenanceRequestStatus.ON_HOLD,
        MaintenanceRequestStatus.IN_PROGRESS,
        MaintenanceRequestStatus.COMPLETED,
        MaintenanceRequestStatus.REJECTED,
    },
    MaintenanceRequestStatus.APPROVED: {
        MaintenanceRequestStatus.ASSIGNED,
        MaintenanceRequestStatus.ON_HOLD,
        MaintenanceRequestStatus.IN_PROGRESS,
        MaintenanceRequestStatus.REJECTED,
    },
    MaintenanceRequestStatus.ASSIGNED: {
        MaintenanceRequestStatus.ON_HOLD,
        MaintenanceRequestStatus.IN_PROGRESS,
        MaintenanceRequestStatus.REJECTED,
    },
    MaintenanceRequestStatus.IN_PROGRESS: {
        MaintenanceRequestStatus.ON_HOLD,
        MaintenanceRequestStatus.COMPLETED,
    },
    MaintenanceRequestStatus.ON_HOLD: {
        MaintenanceRequestStatus.UNDER_REVIEW,
        MaintenanceRequestStatus.APPROVED,
        MaintenanceRequestStatus.IN_PROGRESS,
        MaintenanceRequestStatus.COMPLETED,
        MaintenanceRequestStatus.REJECTED,
    },
    MaintenanceRequestStatus.REOPENED: {
        MaintenanceRequestStatus.UNDER_REVIEW,
        MaintenanceRequestStatus.APPROVED,
        MaintenanceRequestStatus.IN_PROGRESS,
        MaintenanceRequestStatus.REJECTED,
    },
}


class CanManageMaintenanceRequests(BasePermission):
    allowed_roles = {
        MembershipRole.ORG_ADMIN,
        MembershipRole.PROPERTY_MANAGER,
        MembershipRole.ESTATE_OFFICER,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        membership = get_active_membership(request, view)
        return bool(membership and membership.role in self.allowed_roles)


class CanUpdateAssignedWorkOrders(BasePermission):
    allowed_roles = {
        MembershipRole.ORG_ADMIN,
        MembershipRole.PROPERTY_MANAGER,
        MembershipRole.ESTATE_OFFICER,
        MembershipRole.CONTRACTOR,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        membership = get_active_membership(request, view)
        return bool(membership and membership.role in self.allowed_roles)


class CanManageContractors(permissions.BasePermission):
    allowed_roles = {
        MembershipRole.ORG_ADMIN,
        MembershipRole.PROPERTY_MANAGER,
        MembershipRole.ESTATE_OFFICER,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        membership = get_active_membership(request, view)
        return bool(membership and membership.role in self.allowed_roles)


class ContractorViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    organization_field = "organization"
    queryset = Contractor.objects.select_related("organization", "user").filter(
        organization__is_active=True,
        organization__is_deleted=False,
    )
    serializer_class = ContractorSerializer
    permission_classes = [CanManageContractors]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["service_category", "status"]
    search_fields = ["name", "company_name", "email", "phone"]
    ordering_fields = ["name", "company_name", "service_category", "status", "created_at"]
    ordering = ["name", "id"]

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
            message="Contractors retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        contractor = self.get_object()
        return success_response(
            data=self.get_serializer(contractor).data,
            message="Contractor retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create contractor. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        contractor = serializer.save(organization=self.get_active_organization())
        return success_response(
            data=self.get_serializer(contractor).data,
            message="Contractor created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        contractor = self.get_object()
        serializer = self.get_serializer(
            contractor,
            data=request.data,
            partial=partial,
        )
        if not serializer.is_valid():
            return error_response(
                message="Failed to update contractor. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        contractor = serializer.save()
        return success_response(
            data=self.get_serializer(contractor).data,
            message="Contractor updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(
            data=None,
            message="Contractor deleted successfully.",
        )


class ResidentMaintenanceRequestsView(APIView):
    permission_classes = [IsTenantResident]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def get(self, request):
        membership = get_active_membership(request, self)
        queryset = MaintenanceRequest.objects.filter(
            organization=membership.organization,
            organization__is_active=True,
            organization__is_deleted=False,
            tenant__user=request.user,
            tenant__organization=membership.organization,
            tenant__is_deleted=False,
            is_deleted=False,
        ).select_related(
            "property",
            "property_unit",
            "tenancy",
            "tenant",
        ).prefetch_related(
            "photos",
            Prefetch(
                "updates",
                queryset=MaintenanceRequestUpdate.objects.select_related("created_by"),
            ),
        )
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = ResidentMaintenanceRequestSerializer(
            page,
            many=True,
            context={"request": request},
        )
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        membership = get_active_membership(request, self)
        serializer = ResidentMaintenanceRequestSerializer(
            data=request.data,
            context={
                "request": request,
                "organization": membership.organization,
            },
        )
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            maintenance_request = serializer.save()
            MaintenanceRequestUpdate.objects.create(
                maintenance_request=maintenance_request,
                status=MaintenanceRequestStatus.SUBMITTED,
                response="Maintenance request submitted.",
                author_type=MaintenanceRequestUpdateAuthorType.RESIDENT,
                created_by=request.user,
            )
        return success_response(
            data=ResidentMaintenanceRequestSerializer(
                maintenance_request,
                context=serializer.context,
            ).data,
            message="Maintenance request submitted successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class ResidentMaintenanceRequestFeedbackView(APIView):
    permission_classes = [IsTenantResident]

    def post(self, request, request_id):
        membership = get_active_membership(request, self)
        serializer = ResidentMaintenanceFeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action = serializer.validated_data["action"]
        feedback = serializer.validated_data["feedback"]
        target_status = (
            MaintenanceRequestStatus.CONFIRMED
            if action == "CONFIRM"
            else MaintenanceRequestStatus.REOPENED
        )

        with transaction.atomic():
            maintenance_request = (
                MaintenanceRequest.objects.select_for_update()
                .filter(
                    id=request_id,
                    organization=membership.organization,
                    organization__is_active=True,
                    organization__is_deleted=False,
                    tenant__user=request.user,
                    tenant__organization=membership.organization,
                    tenant__is_deleted=False,
                    is_deleted=False,
                )
                .first()
            )
            if not maintenance_request:
                raise NotFound("The maintenance request was not found.")
            if maintenance_request.status != MaintenanceRequestStatus.COMPLETED:
                raise ValidationError(
                    {"status": "You can only confirm or reopen a completed request."}
                )

            if action == "CONFIRM":
                response = "Resident confirmed that the issue is resolved."
                if feedback:
                    response = f"{response} Feedback: {feedback}"
            else:
                response = f"Resident requested that the issue be reopened: {feedback}"

            maintenance_request.status = target_status
            maintenance_request.save(update_fields=["status", "updated_at"])
            update = MaintenanceRequestUpdate.objects.create(
                maintenance_request=maintenance_request,
                status=target_status,
                response=response,
                author_type=MaintenanceRequestUpdateAuthorType.RESIDENT,
                created_by=request.user,
            )

        return success_response(
            data=MaintenanceRequestUpdateSerializer(
                update,
                context={"request": request},
            ).data,
            message=(
                "Resolution confirmed."
                if action == "CONFIRM"
                else "The maintenance request has been reopened."
            ),
            status_code=status.HTTP_201_CREATED,
        )


class ManagementMaintenanceRequestListView(APIView):
    permission_classes = [CanManageMaintenanceRequests]

    def get(self, request):
        membership = get_active_membership(request, self)
        queryset = MaintenanceRequest.objects.filter(
            organization=membership.organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        )

        status_filter = request.query_params.get("status")
        if status_filter:
            if status_filter not in MaintenanceRequestStatus.values:
                raise ValidationError({"status": "Select a valid maintenance status."})
            queryset = queryset.filter(status=status_filter)

        category_filter = request.query_params.get("category")
        if category_filter:
            if category_filter not in MaintenanceRequestCategory.values:
                raise ValidationError({"category": "Select a valid maintenance category."})
            queryset = queryset.filter(category=category_filter)

        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(description__icontains=search)
                | Q(property__property_name__icontains=search)
                | Q(property_unit__unit_name__icontains=search)
                | Q(tenant__first_name__icontains=search)
                | Q(tenant__last_name__icontains=search)
            )

        queryset = queryset.select_related(
            "property",
            "property_unit",
            "tenancy",
            "tenant",
        ).prefetch_related(
            "photos",
            Prefetch(
                "updates",
                queryset=MaintenanceRequestUpdate.objects.select_related("created_by"),
            ),
        )
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = ResidentMaintenanceRequestSerializer(
            page,
            many=True,
            context={"request": request},
        )
        return paginator.get_paginated_response(serializer.data)


class WorkOrderListView(APIView):
    permission_classes = [CanUpdateAssignedWorkOrders]

    def get(self, request):
        membership = get_active_membership(request, self)
        queryset = WorkOrder.objects.filter(
            organization=membership.organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        ).select_related(
            "maintenance_request",
            "maintenance_request__property",
            "maintenance_request__property_unit",
            "maintenance_request__tenant",
            "assigned_to",
            "assigned_contractor",
            "assigned_contractor__user",
            "created_by",
        )

        if membership.role == MembershipRole.CONTRACTOR:
            queryset = queryset.filter(
                Q(assigned_to=request.user)
                | Q(assigned_contractor__user=request.user)
            ).distinct()

        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        priority_filter = request.query_params.get("priority")
        if priority_filter:
            queryset = queryset.filter(priority=priority_filter)
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(work_order_reference__icontains=search)
                | Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(maintenance_request__property__property_name__icontains=search)
                | Q(maintenance_request__tenant__first_name__icontains=search)
                | Q(maintenance_request__tenant__last_name__icontains=search)
            )

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = WorkOrderSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        membership = get_active_membership(request, self)
        serializer = WorkOrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        maintenance_request = MaintenanceRequest.objects.filter(
            id=serializer.validated_data["maintenance_request_id"],
            organization=membership.organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        ).select_related("property", "tenant").first()
        if not maintenance_request:
            raise NotFound("The maintenance request was not found.")
        if maintenance_request.status in {
            MaintenanceRequestStatus.REJECTED,
            MaintenanceRequestStatus.COMPLETED,
            MaintenanceRequestStatus.CONFIRMED,
        }:
            raise ValidationError(
                {"maintenance_request_id": "A work order cannot be created for this request status."}
            )
        if hasattr(maintenance_request, "work_order"):
            raise ValidationError(
                {"maintenance_request_id": "This maintenance request already has a work order."}
            )

        with transaction.atomic():
            work_order = WorkOrder.objects.create(
                organization=membership.organization,
                maintenance_request=maintenance_request,
                title=serializer.validated_data["title"],
                description=serializer.validated_data.get("description", ""),
                priority=serializer.validated_data["priority"],
                scheduled_date=serializer.validated_data.get("scheduled_date"),
                created_by=request.user,
            )
        return success_response(
            data=WorkOrderSerializer(work_order, context={"request": request}).data,
            message="Work order created successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class WorkOrderCostsView(APIView):
    permission_classes = [CanUpdateAssignedWorkOrders]

    def get_work_order(self, request, work_order_id, membership):
        work_order = WorkOrder.objects.filter(
            id=work_order_id,
            organization=membership.organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        ).first()
        if membership.role == MembershipRole.CONTRACTOR and (
            not work_order or not is_work_order_assigned_to_user(work_order, request.user)
        ):
            return None
        return work_order

    def get(self, request, work_order_id):
        membership = get_active_membership(request, self)
        work_order = self.get_work_order(request, work_order_id, membership)
        if not work_order:
            raise NotFound("The work order was not found.")

        costs = WorkOrderCost.objects.filter(
            work_order=work_order,
            organization=membership.organization,
        ).select_related("created_by")
        totals = {
            row["category"]: row["total"]
            for row in costs.values("category").annotate(total=Sum("amount"))
        }
        category_totals = [
            {
                "category": category,
                "category_display": label,
                "amount": totals.get(category, 0),
            }
            for category, label in WorkOrderCostCategory.choices
        ]
        return success_response(
            data={
                "work_order_id": work_order.id,
                "currency": membership.organization.currency,
                "costs": WorkOrderCostSerializer(costs, many=True).data,
                "totals_by_category": category_totals,
                "total_amount": sum(totals.values(), 0),
            },
            message="Work-order costs retrieved successfully.",
        )

    def post(self, request, work_order_id):
        membership = get_active_membership(request, self)
        serializer = WorkOrderCostCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            work_order = (
                WorkOrder.objects.select_for_update()
                .filter(
                    id=work_order_id,
                    organization=membership.organization,
                    organization__is_active=True,
                    organization__is_deleted=False,
                    is_deleted=False,
                )
                .first()
            )
            if not work_order:
                raise NotFound("The work order was not found.")
            if (
                membership.role == MembershipRole.CONTRACTOR
                and not is_work_order_assigned_to_user(work_order, request.user)
            ):
                raise NotFound("The work order was not found.")
            if work_order.status == WorkOrderStatus.CANCELLED:
                raise ValidationError(
                    {"work_order": "Costs cannot be added to a cancelled work order."}
                )

            cost = WorkOrderCost.objects.create(
                organization=membership.organization,
                work_order=work_order,
                created_by=request.user,
                currency=membership.organization.currency,
                **serializer.validated_data,
            )
        return success_response(
            data=WorkOrderCostSerializer(cost).data,
            message="Work-order cost recorded successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class WorkOrderPhotosView(APIView):
    permission_classes = [CanUpdateAssignedWorkOrders]
    parser_classes = [JSONParser, FormParser, MultiPartParser]
    max_photos_per_phase = 10

    def get_work_order(self, request, work_order_id, membership):
        work_order = WorkOrder.objects.filter(
            id=work_order_id,
            organization=membership.organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        ).first()
        if membership.role == MembershipRole.CONTRACTOR and (
            not work_order or not is_work_order_assigned_to_user(work_order, request.user)
        ):
            return None
        return work_order

    def get(self, request, work_order_id):
        membership = get_active_membership(request, self)
        work_order = self.get_work_order(request, work_order_id, membership)
        if not work_order:
            raise NotFound("The work order was not found.")
        photos = WorkOrderPhoto.objects.filter(
            work_order=work_order,
            organization=membership.organization,
        ).select_related("uploaded_by")
        return success_response(
            data=WorkOrderPhotoSerializer(photos, many=True).data,
            message="Work-order photos retrieved successfully.",
        )

    def post(self, request, work_order_id):
        membership = get_active_membership(request, self)
        serializer = WorkOrderPhotoCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phase = serializer.validated_data["phase"]
        upload = serializer.validated_data["photo"]
        with transaction.atomic():
            work_order = (
                WorkOrder.objects.select_for_update()
                .filter(
                    id=work_order_id,
                    organization=membership.organization,
                    organization__is_active=True,
                    organization__is_deleted=False,
                    is_deleted=False,
                )
                .first()
            )
            if not work_order or (
                membership.role == MembershipRole.CONTRACTOR
                and not is_work_order_assigned_to_user(work_order, request.user)
            ):
                raise NotFound("The work order was not found.")
            photo_count = WorkOrderPhoto.objects.filter(
                work_order=work_order,
                organization=membership.organization,
                phase=phase,
            ).count()
            if photo_count >= self.max_photos_per_phase:
                raise ValidationError(
                    {"photo": "A maximum of 10 photos may be uploaded for each phase."}
                )
            photo = WorkOrderPhoto.objects.create(
                organization=membership.organization,
                work_order=work_order,
                phase=phase,
                file=upload,
                original_filename=upload.name,
                uploaded_by=request.user,
            )
        return success_response(
            data=WorkOrderPhotoSerializer(photo).data,
            message="Work-order photo uploaded successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class WorkOrderPhotoDownloadView(APIView):
    permission_classes = [CanUpdateAssignedWorkOrders]

    def get(self, request, work_order_id, photo_id):
        membership = get_active_membership(request, self)
        photo = WorkOrderPhoto.objects.filter(
            id=photo_id,
            work_order_id=work_order_id,
            organization=membership.organization,
            work_order__organization=membership.organization,
            work_order__organization__is_active=True,
            work_order__organization__is_deleted=False,
            work_order__is_deleted=False,
        ).select_related("work_order").first()
        if not photo or (
            membership.role == MembershipRole.CONTRACTOR
            and not is_work_order_assigned_to_user(photo.work_order, request.user)
        ):
            raise NotFound("The work-order photo was not found.")

        extension = photo.file.name.rsplit(".", 1)[-1].lower()
        content_type = {
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "png": "image/png",
            "webp": "image/webp",
        }.get(extension, "application/octet-stream")
        response = FileResponse(
            photo.file.open("rb"),
            as_attachment=False,
            filename=photo.original_filename,
            content_type=content_type,
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class PropertyMaintenanceHistoryView(APIView):
    permission_classes = [CanManageMaintenanceRequests]

    def get(self, request, property_id):
        membership = get_active_membership(request, self)
        property_exists = Property.objects.filter(
            id=property_id,
            organization=membership.organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        ).exists()
        if not property_exists:
            raise NotFound("The property was not found.")

        queryset = MaintenanceRequest.objects.filter(
            property_id=property_id,
            organization=membership.organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        ).order_by("-created_at", "id").select_related(
            "property_unit",
            "tenant",
            "work_order",
        ).prefetch_related(
            Prefetch(
                "updates",
                queryset=MaintenanceRequestUpdate.objects.select_related("created_by"),
            ),
            Prefetch(
                "work_order__updates",
                queryset=WorkOrderUpdate.objects.select_related("created_by"),
            ),
            Prefetch(
                "work_order__photos",
                queryset=WorkOrderPhoto.objects.select_related("uploaded_by"),
            ),
            "work_order__cost_entries",
        )
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = PropertyMaintenanceHistorySerializer(
            page,
            many=True,
            context={"request": request},
        )
        return paginator.get_paginated_response(serializer.data)


class WorkOrderDetailView(APIView):
    permission_classes = [CanUpdateAssignedWorkOrders]

    def get_work_order(self, request, work_order_id):
        membership = get_active_membership(request, self)
        queryset = (
            WorkOrder.objects.filter(
                id=work_order_id,
                organization=membership.organization,
                organization__is_active=True,
                organization__is_deleted=False,
                is_deleted=False,
            )
            .select_related(
                "maintenance_request",
                "maintenance_request__property",
                "maintenance_request__property_unit",
                "maintenance_request__tenant",
                "assigned_to",
                "assigned_contractor",
                "assigned_contractor__user",
                "created_by",
            )
            .first()
        )
        if membership.role == MembershipRole.CONTRACTOR and (
            not queryset or not is_work_order_assigned_to_user(queryset, request.user)
        ):
            return None
        return queryset

    def get(self, request, work_order_id):
        work_order = self.get_work_order(request, work_order_id)
        if not work_order:
            raise NotFound("The work order was not found.")
        return success_response(
            data=WorkOrderSerializer(work_order, context={"request": request}).data,
            message="Work order retrieved successfully.",
        )

    def patch(self, request, work_order_id):
        membership = get_active_membership(request, self)
        if membership.role == MembershipRole.CONTRACTOR:
            raise ValidationError(
                {"detail": "Contractors may update work orders only through status updates."}
            )
        work_order = self.get_work_order(request, work_order_id)
        if not work_order:
            raise NotFound("The work order was not found.")
        serializer = WorkOrderUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if not serializer.validated_data:
            raise ValidationError({"detail": "Provide at least one field to update."})
        for field, value in serializer.validated_data.items():
            setattr(work_order, field, value)
        work_order.save()
        return success_response(
            data=WorkOrderSerializer(work_order, context={"request": request}).data,
            message="Work order updated successfully.",
        )

    def delete(self, request, work_order_id):
        membership = get_active_membership(request, self)
        if membership.role == MembershipRole.CONTRACTOR:
            raise ValidationError(
                {"detail": "Contractors cannot delete work orders."}
            )
        work_order = self.get_work_order(request, work_order_id)
        if not work_order:
            raise NotFound("The work order was not found.")
        if work_order.status not in {"DRAFT", "CANCELLED"}:
            raise ValidationError(
                {"status": "Only draft or cancelled work orders can be deleted."}
            )
        work_order.delete()
        return success_response(
            data=None,
            message="Work order deleted successfully.",
            status_code=status.HTTP_200_OK,
        )


class WorkOrderAssigneeListView(APIView):
    permission_classes = [CanManageMaintenanceRequests]

    def get(self, request):
        membership = get_active_membership(request, self)
        linked_contractors = Contractor.objects.filter(
            organization=membership.organization,
            is_deleted=False,
            user__isnull=False,
        )
        contractors = Contractor.objects.filter(
            organization=membership.organization,
            status=ContractorStatus.ACTIVE,
            is_deleted=False,
            user__is_active=True,
            user__memberships__organization=membership.organization,
            user__memberships__role=MembershipRole.CONTRACTOR,
            user__memberships__status=MembershipStatus.ACTIVE,
            user__memberships__is_deleted=False,
        ).select_related("user").distinct()
        linked_contractor_user_ids = linked_contractors.values("user_id")
        memberships = OrganizationMembership.objects.filter(
            organization=membership.organization,
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
            user__is_active=True,
        ).filter(
            role__in={
                MembershipRole.ESTATE_OFFICER,
                MembershipRole.CONTRACTOR,
                MembershipRole.ORG_ADMIN,
                MembershipRole.PROPERTY_MANAGER,
            }
        ).exclude(user_id__in=linked_contractor_user_ids).select_related("user")

        rows = [
            {
                "id": member.user_id,
                "user_id": member.user_id,
                "name": member.user.full_name or member.user.email,
                "email": member.user.email,
                "role": member.role,
                "assignment_type": "USER",
            }
            for member in memberships
        ]
        rows.extend(
            {
                "id": contractor.id,
                "user_id": contractor.user_id,
                "name": contractor.name,
                "email": contractor.user.email,
                "role": MembershipRole.CONTRACTOR,
                "assignment_type": "CONTRACTOR",
            }
            for contractor in contractors
        )
        return success_response(
            data=WorkOrderAssigneeSerializer(rows, many=True).data,
            message="Work-order assignees retrieved successfully.",
        )


class WorkOrderAssignmentView(APIView):
    permission_classes = [CanManageMaintenanceRequests]

    @transaction.atomic
    def post(self, request, work_order_id):
        membership = get_active_membership(request, self)
        work_order = (
            WorkOrder.objects.select_for_update()
            .filter(
                id=work_order_id,
                organization=membership.organization,
                organization__is_active=True,
                organization__is_deleted=False,
                is_deleted=False,
            )
            .select_related("maintenance_request")
            .first()
        )
        if not work_order:
            raise NotFound("The work order was not found.")
        if work_order.status in {WorkOrderStatus.COMPLETED, WorkOrderStatus.CANCELLED}:
            raise ValidationError({"status": "Completed or cancelled work orders cannot be reassigned."})

        serializer = WorkOrderAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contractor = None
        if "contractor_id" in serializer.validated_data:
            contractor = Contractor.objects.filter(
                id=serializer.validated_data["contractor_id"],
                organization=membership.organization,
                status=ContractorStatus.ACTIVE,
                is_deleted=False,
                user__is_active=True,
                user__memberships__organization=membership.organization,
                user__memberships__role=MembershipRole.CONTRACTOR,
                user__memberships__status=MembershipStatus.ACTIVE,
                user__memberships__is_deleted=False,
            ).select_related("user").first()
            if not contractor:
                raise ValidationError(
                    {"contractor_id": "Select an active contractor with an account in this organization."}
                )
            assignee = contractor.user
            assignee_label = contractor.name
        else:
            assignee_membership = OrganizationMembership.objects.filter(
                organization=membership.organization,
                user_id=serializer.validated_data["assigned_to"],
                status=MembershipStatus.ACTIVE,
                is_deleted=False,
                user__is_active=True,
            ).filter(
                role__in={
                    MembershipRole.ESTATE_OFFICER,
                    MembershipRole.CONTRACTOR,
                    MembershipRole.ORG_ADMIN,
                    MembershipRole.PROPERTY_MANAGER,
                }
            ).select_related("user").first()
            if not assignee_membership:
                raise ValidationError(
                    {"assigned_to": "Select an active organization operations user."}
                )
            assignee = assignee_membership.user
            if assignee_membership.role == MembershipRole.CONTRACTOR:
                contractor = Contractor.objects.filter(
                    organization=membership.organization,
                    user=assignee,
                    status=ContractorStatus.ACTIVE,
                    is_deleted=False,
                ).first()
            assignee_label = (
                contractor.name
                if contractor
                else assignee.full_name or assignee.email
            )

        with transaction.atomic():
            work_order.assigned_to = assignee
            work_order.assigned_contractor = contractor
            work_order.assigned_by = request.user
            work_order.assigned_at = timezone.now()
            if work_order.status == WorkOrderStatus.DRAFT:
                work_order.status = WorkOrderStatus.SCHEDULED
            work_order.save()
            WorkOrderUpdate.objects.create(
                work_order=work_order,
                status=work_order.status,
                notes=f"Assigned to {assignee_label}.",
                created_by=request.user,
            )
            maintenance_request = work_order.maintenance_request
            if maintenance_request.status not in {
                MaintenanceRequestStatus.ASSIGNED,
                MaintenanceRequestStatus.IN_PROGRESS,
                MaintenanceRequestStatus.COMPLETED,
            }:
                maintenance_request.status = MaintenanceRequestStatus.ASSIGNED
                maintenance_request.save(update_fields=["status", "updated_at"])
                MaintenanceRequestUpdate.objects.create(
                    maintenance_request=maintenance_request,
                    status=MaintenanceRequestStatus.ASSIGNED,
                    response="A work order was created and assigned to operations staff.",
                    author_type=MaintenanceRequestUpdateAuthorType.SYSTEM,
                    created_by=request.user,
                )

        return success_response(
            data=WorkOrderSerializer(work_order, context={"request": request}).data,
            message="Work order assigned successfully.",
        )


WORK_ORDER_STATUS_TRANSITIONS = {
    WorkOrderStatus.DRAFT: {
        WorkOrderStatus.SCHEDULED,
        WorkOrderStatus.CANCELLED,
    },
    WorkOrderStatus.SCHEDULED: {
        WorkOrderStatus.IN_PROGRESS,
        WorkOrderStatus.ON_HOLD,
        WorkOrderStatus.CANCELLED,
    },
    WorkOrderStatus.IN_PROGRESS: {
        WorkOrderStatus.ON_HOLD,
        WorkOrderStatus.COMPLETED,
    },
    WorkOrderStatus.ON_HOLD: {
        WorkOrderStatus.SCHEDULED,
        WorkOrderStatus.IN_PROGRESS,
        WorkOrderStatus.CANCELLED,
    },
}


def is_work_order_assigned_to_user(work_order, user):
    return work_order.assigned_to_id == user.id or (
        work_order.assigned_contractor_id
        and work_order.assigned_contractor.user_id == user.id
    )


class WorkOrderStatusView(APIView):
    permission_classes = [CanUpdateAssignedWorkOrders]

    @transaction.atomic
    def post(self, request, work_order_id):
        membership = get_active_membership(request, self)
        work_order = (
            WorkOrder.objects.select_for_update()
            .filter(
                id=work_order_id,
                organization=membership.organization,
                organization__is_active=True,
                organization__is_deleted=False,
                is_deleted=False,
            )
            .select_related("maintenance_request")
            .first()
        )
        if not work_order:
            raise NotFound("The work order was not found.")

        is_assigned_contractor = (
            membership.role == MembershipRole.CONTRACTOR
            and is_work_order_assigned_to_user(work_order, request.user)
        )
        if membership.role == MembershipRole.CONTRACTOR and not is_assigned_contractor:
            raise ValidationError(
                {"detail": "Contractors can update only work orders assigned to them."}
            )

        serializer = WorkOrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_status = serializer.validated_data["status"]
        if (
            target_status != work_order.status
            and target_status not in WORK_ORDER_STATUS_TRANSITIONS.get(work_order.status, set())
        ):
            raise ValidationError(
                {"status": "This work order cannot move to the selected status."}
            )

        with transaction.atomic():
            work_order.status = target_status
            now = timezone.now()
            if target_status == WorkOrderStatus.IN_PROGRESS:
                work_order.started_at = work_order.started_at or now
            if target_status == WorkOrderStatus.COMPLETED:
                work_order.completed_at = now
                work_order.completion_notes = serializer.validated_data["notes"]
            work_order.save()
            WorkOrderUpdate.objects.create(
                work_order=work_order,
                status=target_status,
                notes=serializer.validated_data["notes"],
                created_by=request.user,
            )

            maintenance_request = work_order.maintenance_request
            maintenance_status = None
            if target_status == WorkOrderStatus.IN_PROGRESS:
                maintenance_status = MaintenanceRequestStatus.IN_PROGRESS
            elif target_status == WorkOrderStatus.COMPLETED:
                maintenance_status = MaintenanceRequestStatus.COMPLETED
            elif target_status == WorkOrderStatus.ON_HOLD:
                maintenance_status = MaintenanceRequestStatus.ON_HOLD
            if maintenance_status:
                maintenance_request.status = maintenance_status
                maintenance_request.save(update_fields=["status", "updated_at"])
                MaintenanceRequestUpdate.objects.create(
                    maintenance_request=maintenance_request,
                    status=maintenance_status,
                    response=serializer.validated_data["notes"],
                    author_type=MaintenanceRequestUpdateAuthorType.MANAGEMENT,
                    created_by=request.user,
                )

        return success_response(
            data=WorkOrderSerializer(work_order, context={"request": request}).data,
            message="Work-order status updated successfully.",
        )


class ManagementMaintenanceRequestDetailView(APIView):
    permission_classes = [CanManageMaintenanceRequests]

    def get(self, request, request_id):
        membership = get_active_membership(request, self)
        maintenance_request = (
            MaintenanceRequest.objects.filter(
                id=request_id,
                organization=membership.organization,
                organization__is_active=True,
                organization__is_deleted=False,
                is_deleted=False,
            )
            .select_related("property", "property_unit", "tenancy", "tenant")
            .prefetch_related(
                "photos",
                Prefetch(
                    "updates",
                    queryset=MaintenanceRequestUpdate.objects.select_related(
                        "created_by"
                    ),
                ),
            )
            .first()
        )
        if not maintenance_request:
            raise NotFound("The maintenance request was not found.")
        serializer = ResidentMaintenanceRequestSerializer(
            maintenance_request,
            context={"request": request},
        )
        return success_response(
            data=serializer.data,
            message="Maintenance request retrieved successfully.",
        )


class ManagementMaintenanceRequestUpdateView(APIView):
    permission_classes = [CanManageMaintenanceRequests]

    def post(self, request, request_id):
        membership = get_active_membership(request, self)
        serializer = ManagementMaintenanceRequestUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_status = serializer.validated_data["status"]

        with transaction.atomic():
            maintenance_request = (
                MaintenanceRequest.objects.select_for_update()
                .filter(
                    id=request_id,
                    organization=membership.organization,
                    organization__is_active=True,
                    organization__is_deleted=False,
                    is_deleted=False,
                )
                .first()
            )
            if not maintenance_request:
                raise NotFound("The maintenance request was not found.")

            if target_status != maintenance_request.status and target_status not in (
                MANAGEMENT_STATUS_TRANSITIONS.get(maintenance_request.status, set())
            ):
                raise ValidationError(
                    {"status": "This request cannot move to the selected status."}
                )

            maintenance_request.status = target_status
            maintenance_request.save(update_fields=["status", "updated_at"])
            update = MaintenanceRequestUpdate.objects.create(
                maintenance_request=maintenance_request,
                status=target_status,
                response=serializer.validated_data["response"],
                author_type=MaintenanceRequestUpdateAuthorType.MANAGEMENT,
                created_by=request.user,
            )
            tenant_user = maintenance_request.tenant.user
            if tenant_user and tenant_user.is_active:
                create_notification(
                    organization=membership.organization,
                    user=tenant_user,
                    category=NotificationCategory.MAINTENANCE_UPDATES,
                    title="Maintenance request updated",
                    message=(
                        f"{maintenance_request.property.property_name}: "
                        f"{update.get_status_display()}. {update.response}"
                    ),
                    action_url="/maintenance",
                    dedupe_key=f"maintenance-update:{update.id}",
                )

        return success_response(
            data=MaintenanceRequestUpdateSerializer(
                update,
                context={"request": request},
            ).data,
            message="Maintenance request update sent to the resident.",
            status_code=status.HTTP_201_CREATED,
        )
