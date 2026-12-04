from rest_framework.routers import DefaultRouter

from django.urls import path

from .views import (
    InspectionChecklistItemDetailView,
    InspectionChecklistItemListCreateView,
    InspectionChecklistPhotoDownloadView,
    InspectionChecklistPhotosView,
    HandoverMeterReadingDetailView,
    HandoverMeterReadingListCreateView,
    InspectionHandoverManagementAcknowledgementView,
    InspectionHandoverTenantAcknowledgementView,
    InspectionHandoverView,
    InspectionViewSet,
)


router = DefaultRouter()
router.register(r"", InspectionViewSet, basename="inspection")

urlpatterns = [
    path(
        "<uuid:inspection_id>/handover/",
        InspectionHandoverView.as_view(),
        name="inspection-handover",
    ),
    path(
        "<uuid:inspection_id>/handover/tenant-acknowledgement/",
        InspectionHandoverTenantAcknowledgementView.as_view(),
        name="inspection-handover-tenant-acknowledgement",
    ),
    path(
        "<uuid:inspection_id>/handover/management-acknowledgement/",
        InspectionHandoverManagementAcknowledgementView.as_view(),
        name="inspection-handover-management-acknowledgement",
    ),
    path(
        "<uuid:inspection_id>/handover/meter-readings/",
        HandoverMeterReadingListCreateView.as_view(),
        name="handover-meter-readings",
    ),
    path(
        "<uuid:inspection_id>/handover/meter-readings/<uuid:reading_id>/",
        HandoverMeterReadingDetailView.as_view(),
        name="handover-meter-reading-detail",
    ),
    path(
        "<uuid:inspection_id>/checklist-items/",
        InspectionChecklistItemListCreateView.as_view(),
        name="inspection-checklist-items",
    ),
    path(
        "<uuid:inspection_id>/checklist-items/<uuid:item_id>/",
        InspectionChecklistItemDetailView.as_view(),
        name="inspection-checklist-item-detail",
    ),
    path(
        "<uuid:inspection_id>/checklist-items/<uuid:item_id>/photos/",
        InspectionChecklistPhotosView.as_view(),
        name="inspection-checklist-photos",
    ),
    path(
        "<uuid:inspection_id>/checklist-items/<uuid:item_id>/photos/"
        "<uuid:photo_id>/download/",
        InspectionChecklistPhotoDownloadView.as_view(),
        name="inspection-checklist-photo-download",
    ),
] + router.urls
