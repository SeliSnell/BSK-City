from django.db import transaction
from django.http import FileResponse
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, status, viewsets
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.views import APIView

from apps.organizations.models import Organization
from apps.organizations.roles import MembershipRole
from common.pagination import StandardResultsSetPagination
from common.permissions import (
    OrganizationScopedQuerySetMixin,
    get_active_membership,
    get_active_organization_id,
)
from common.responses import error_response, success_response

from .models import (
    HandoverMeterReading,
    Inspection,
    InspectionChecklistItem,
    InspectionChecklistPhoto,
    InspectionHandoverRecord,
    InspectionType,
)
from .serializers import (
    MAX_INSPECTION_CHECKLIST_PHOTOS,
    HandoverMeterReadingSerializer,
    InspectionChecklistItemSerializer,
    InspectionChecklistPhotoCreateSerializer,
    InspectionChecklistPhotoSerializer,
    InspectionHandoverRecordSerializer,
    InspectionSerializer,
    ManagementHandoverAcknowledgementSerializer,
    TenantHandoverAcknowledgementSerializer,
)


class CanManageInspections(permissions.BasePermission):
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


class InspectionViewSet(OrganizationScopedQuerySetMixin, viewsets.ModelViewSet):
    organization_field = "organization"
    queryset = Inspection.objects.select_related(
        "organization",
        "property",
        "property_unit",
        "tenancy",
        "inspector",
        "created_by",
    ).filter(
        organization__is_active=True,
        organization__is_deleted=False,
    )
    serializer_class = InspectionSerializer
    permission_classes = [CanManageInspections]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = [
        "inspection_type",
        "status",
        "property",
        "property_unit",
        "tenancy",
        "inspector",
    ]
    search_fields = [
        "property__property_name",
        "property__property_reference",
        "property_unit__unit_name",
        "property_unit__unit_reference",
        "tenancy__agreement_reference",
        "inspector__first_name",
        "inspector__last_name",
        "inspector__email",
        "summary",
    ]
    ordering_fields = ["inspection_date", "inspection_type", "status", "created_at"]
    ordering = ["-inspection_date", "-created_at", "id"]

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
            message="Inspections retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        inspection = self.get_object()
        return success_response(
            data=self.get_serializer(inspection).data,
            message="Inspection retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Failed to create inspection. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        inspection = serializer.save()
        return success_response(
            data=self.get_serializer(inspection).data,
            message="Inspection created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        inspection = self.get_object()
        serializer = self.get_serializer(
            inspection,
            data=request.data,
            partial=partial,
        )
        if not serializer.is_valid():
            return error_response(
                message="Failed to update inspection. Please check the provided data.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        inspection = serializer.save()
        return success_response(
            data=self.get_serializer(inspection).data,
            message="Inspection updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return success_response(data=None, message="Inspection deleted successfully.")


class InspectionScopedAPIView(APIView):
    permission_classes = [CanManageInspections]

    def get_organization(self):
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

    def get_inspection(self, inspection_id):
        organization = self.get_organization()
        inspection = Inspection.objects.filter(
            id=inspection_id,
            organization=organization,
            organization__is_active=True,
            organization__is_deleted=False,
        ).first()
        if not inspection:
            raise NotFound("Inspection not found.")
        return organization, inspection

    def get_checklist_item(self, inspection, item_id):
        item = InspectionChecklistItem.objects.filter(
            id=item_id,
            inspection=inspection,
            organization=inspection.organization,
        ).select_related("created_by").prefetch_related(
            "photos",
            "photos__uploaded_by",
        ).first()
        if not item:
            raise NotFound("Inspection checklist item not found.")
        return item

    def get_handover(self, inspection):
        handover = InspectionHandoverRecord.objects.filter(
            inspection=inspection,
            organization=inspection.organization,
        ).select_related(
            "inspection",
            "tenancy",
            "tenancy__tenant",
            "tenant_acknowledgement_recorded_by",
            "management_acknowledged_by",
            "created_by",
        ).prefetch_related("meter_readings", "meter_readings__recorded_by").first()
        if not handover:
            raise NotFound("Handover record not found.")
        return handover


class InspectionChecklistItemListCreateView(InspectionScopedAPIView):
    def get(self, request, inspection_id):
        _, inspection = self.get_inspection(inspection_id)
        items = InspectionChecklistItem.objects.filter(
            inspection=inspection,
            organization=inspection.organization,
        ).select_related("created_by").prefetch_related(
            "photos",
            "photos__uploaded_by",
        )
        return success_response(
            data=InspectionChecklistItemSerializer(items, many=True).data,
            message="Inspection checklist items retrieved successfully.",
        )

    def post(self, request, inspection_id):
        organization, inspection = self.get_inspection(inspection_id)
        serializer = InspectionChecklistItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = serializer.save(
            organization=organization,
            inspection=inspection,
            created_by=request.user,
        )
        return success_response(
            data=InspectionChecklistItemSerializer(item).data,
            message="Inspection checklist item created successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class InspectionChecklistItemDetailView(InspectionScopedAPIView):
    def get(self, request, inspection_id, item_id):
        _, inspection = self.get_inspection(inspection_id)
        item = self.get_checklist_item(inspection, item_id)
        return success_response(
            data=InspectionChecklistItemSerializer(item).data,
            message="Inspection checklist item retrieved successfully.",
        )

    def put(self, request, inspection_id, item_id):
        return self.update(request, inspection_id, item_id, partial=False)

    def patch(self, request, inspection_id, item_id):
        return self.update(request, inspection_id, item_id, partial=True)

    def update(self, request, inspection_id, item_id, partial):
        _, inspection = self.get_inspection(inspection_id)
        item = self.get_checklist_item(inspection, item_id)
        serializer = InspectionChecklistItemSerializer(
            item,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        item = serializer.save()
        return success_response(
            data=InspectionChecklistItemSerializer(item).data,
            message="Inspection checklist item updated successfully.",
        )

    def delete(self, request, inspection_id, item_id):
        _, inspection = self.get_inspection(inspection_id)
        item = self.get_checklist_item(inspection, item_id)
        item.delete()
        return success_response(
            data=None,
            message="Inspection checklist item deleted successfully.",
        )


class InspectionChecklistPhotosView(InspectionScopedAPIView):
    parser_classes = [JSONParser, FormParser, MultiPartParser]
    max_photos_per_item = MAX_INSPECTION_CHECKLIST_PHOTOS

    def get(self, request, inspection_id, item_id):
        _, inspection = self.get_inspection(inspection_id)
        item = self.get_checklist_item(inspection, item_id)
        photos = InspectionChecklistPhoto.objects.filter(
            organization=inspection.organization,
            inspection=inspection,
            checklist_item=item,
        ).select_related("uploaded_by")
        return success_response(
            data=InspectionChecklistPhotoSerializer(photos, many=True).data,
            message="Inspection checklist photos retrieved successfully.",
        )

    def post(self, request, inspection_id, item_id):
        organization, inspection = self.get_inspection(inspection_id)
        serializer = InspectionChecklistPhotoCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        upload = serializer.validated_data["photo"]
        with transaction.atomic():
            item = (
                InspectionChecklistItem.objects.select_for_update()
                .filter(
                    id=item_id,
                    inspection=inspection,
                    organization=organization,
                )
                .first()
            )
            if not item:
                raise NotFound("Inspection checklist item not found.")
            photo_count = InspectionChecklistPhoto.objects.filter(
                organization=organization,
                inspection=inspection,
                checklist_item=item,
            ).count()
            if photo_count >= self.max_photos_per_item:
                raise ValidationError(
                    {"photo": "A maximum of 10 photos may be uploaded per checklist item."}
                )
            photo = InspectionChecklistPhoto.objects.create(
                organization=organization,
                inspection=inspection,
                checklist_item=item,
                file=upload,
                original_filename=upload.name,
                uploaded_by=request.user,
            )
        return success_response(
            data=InspectionChecklistPhotoSerializer(photo).data,
            message="Inspection checklist photo uploaded successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class InspectionChecklistPhotoDownloadView(InspectionScopedAPIView):
    def get(self, request, inspection_id, item_id, photo_id):
        _, inspection = self.get_inspection(inspection_id)
        item = self.get_checklist_item(inspection, item_id)
        photo = InspectionChecklistPhoto.objects.filter(
            id=photo_id,
            organization=inspection.organization,
            inspection=inspection,
            checklist_item=item,
        ).first()
        if not photo:
            raise NotFound("Inspection checklist photo not found.")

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


class InspectionHandoverView(InspectionScopedAPIView):
    def get(self, request, inspection_id):
        _, inspection = self.get_inspection(inspection_id)
        handover = self.get_handover(inspection)
        return success_response(
            data=InspectionHandoverRecordSerializer(handover).data,
            message="Inspection handover retrieved successfully.",
        )

    def post(self, request, inspection_id):
        organization, inspection = self.get_inspection(inspection_id)
        serializer = InspectionHandoverRecordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            inspection = (
                Inspection.objects.select_for_update()
                .filter(id=inspection.id, organization=organization)
                .first()
            )
            if not inspection:
                raise NotFound("Inspection not found.")
            if inspection.inspection_type not in {
                InspectionType.MOVE_IN,
                InspectionType.MOVE_OUT,
            }:
                raise ValidationError(
                    {
                        "inspection": (
                            "Handover records require a move-in or move-out inspection."
                        )
                    }
                )
            if not inspection.tenancy_id:
                raise ValidationError(
                    {"tenancy": "Handover inspections must have a tenancy."}
                )
            if InspectionHandoverRecord.objects.filter(
                inspection=inspection
            ).exists():
                raise ValidationError(
                    {
                        "inspection": (
                            "A handover record already exists for this inspection."
                        )
                    }
                )
            handover = serializer.save(
                organization=organization,
                inspection=inspection,
                tenancy=inspection.tenancy,
                created_by=request.user,
            )
        return success_response(
            data=InspectionHandoverRecordSerializer(handover).data,
            message="Inspection handover created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def put(self, request, inspection_id):
        return self.update(request, inspection_id, partial=False)

    def patch(self, request, inspection_id):
        return self.update(request, inspection_id, partial=True)

    def update(self, request, inspection_id, partial):
        _, inspection = self.get_inspection(inspection_id)
        handover = self.get_handover(inspection)
        serializer = InspectionHandoverRecordSerializer(
            handover,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        handover = serializer.save()
        return success_response(
            data=InspectionHandoverRecordSerializer(handover).data,
            message="Inspection handover updated successfully.",
        )


class InspectionHandoverTenantAcknowledgementView(InspectionScopedAPIView):
    def post(self, request, inspection_id):
        _, inspection = self.get_inspection(inspection_id)
        serializer = TenantHandoverAcknowledgementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            handover = (
                InspectionHandoverRecord.objects.select_for_update()
                .filter(
                    inspection=inspection,
                    organization=inspection.organization,
                )
                .first()
            )
            if not handover:
                raise NotFound("Handover record not found.")
            if handover.tenant_acknowledged:
                raise ValidationError(
                    {"tenant_acknowledged": "Tenant acknowledgement is already recorded."}
                )
            handover.record_tenant_acknowledgement(
                name=serializer.validated_data["acknowledged_by_name"],
                notes=serializer.validated_data.get("notes", ""),
                recorded_by=request.user,
            )
        return success_response(
            data=InspectionHandoverRecordSerializer(handover).data,
            message="Tenant handover acknowledgement recorded successfully.",
        )


class InspectionHandoverManagementAcknowledgementView(InspectionScopedAPIView):
    def post(self, request, inspection_id):
        _, inspection = self.get_inspection(inspection_id)
        serializer = ManagementHandoverAcknowledgementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            handover = (
                InspectionHandoverRecord.objects.select_for_update()
                .filter(
                    inspection=inspection,
                    organization=inspection.organization,
                )
                .first()
            )
            if not handover:
                raise NotFound("Handover record not found.")
            if handover.management_acknowledged:
                raise ValidationError(
                    {
                        "management_acknowledged": (
                            "Management acknowledgement is already recorded."
                        )
                    }
                )
            handover.record_management_acknowledgement(
                notes=serializer.validated_data.get("notes", ""),
                acknowledged_by=request.user,
            )
        return success_response(
            data=InspectionHandoverRecordSerializer(handover).data,
            message="Management handover acknowledgement recorded successfully.",
        )


class HandoverMeterReadingListCreateView(InspectionScopedAPIView):
    def get(self, request, inspection_id):
        _, inspection = self.get_inspection(inspection_id)
        handover = self.get_handover(inspection)
        readings = HandoverMeterReading.objects.filter(
            handover=handover,
            organization=inspection.organization,
        ).select_related("recorded_by")
        return success_response(
            data=HandoverMeterReadingSerializer(readings, many=True).data,
            message="Handover meter readings retrieved successfully.",
        )

    def post(self, request, inspection_id):
        organization, inspection = self.get_inspection(inspection_id)
        handover = self.get_handover(inspection)
        serializer = HandoverMeterReadingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reading = serializer.save(
            organization=organization,
            handover=handover,
            recorded_by=request.user,
        )
        return success_response(
            data=HandoverMeterReadingSerializer(reading).data,
            message="Handover meter reading recorded successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class HandoverMeterReadingDetailView(InspectionScopedAPIView):
    def get_reading(self, inspection, reading_id):
        handover = self.get_handover(inspection)
        reading = HandoverMeterReading.objects.filter(
            id=reading_id,
            handover=handover,
            organization=inspection.organization,
        ).select_related("recorded_by").first()
        if not reading:
            raise NotFound("Handover meter reading not found.")
        return reading

    def get(self, request, inspection_id, reading_id):
        _, inspection = self.get_inspection(inspection_id)
        reading = self.get_reading(inspection, reading_id)
        return success_response(
            data=HandoverMeterReadingSerializer(reading).data,
            message="Handover meter reading retrieved successfully.",
        )

    def put(self, request, inspection_id, reading_id):
        return self.update(request, inspection_id, reading_id, partial=False)

    def patch(self, request, inspection_id, reading_id):
        return self.update(request, inspection_id, reading_id, partial=True)

    def update(self, request, inspection_id, reading_id, partial):
        organization, inspection = self.get_inspection(inspection_id)
        reading = self.get_reading(inspection, reading_id)
        serializer = HandoverMeterReadingSerializer(
            reading,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        reading = serializer.save(
            organization=organization,
            handover=reading.handover,
            recorded_by=reading.recorded_by,
        )
        return success_response(
            data=HandoverMeterReadingSerializer(reading).data,
            message="Handover meter reading updated successfully.",
        )

    def delete(self, request, inspection_id, reading_id):
        _, inspection = self.get_inspection(inspection_id)
        reading = self.get_reading(inspection, reading_id)
        reading.delete()
        return success_response(
            data=None,
            message="Handover meter reading deleted successfully.",
        )
