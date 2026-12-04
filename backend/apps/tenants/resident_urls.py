from django.urls import path

from apps.maintenance.views import (
    ResidentMaintenanceRequestFeedbackView,
    ResidentMaintenanceRequestsView,
)
from apps.communications.views import (
    ResidentAnnouncementListView,
    ResidentAnnouncementReadView,
)

from .views import (
    ResidentAgreementDocumentView,
    ResidentContextView,
    ResidentDashboardView,
    ResidentDocumentDownloadView,
    ResidentDocumentsView,
    ResidentPaymentsView,
)

urlpatterns = [
    path("me/", ResidentContextView.as_view(), name="resident-context"),
    path("dashboard/", ResidentDashboardView.as_view(), name="resident-dashboard"),
    path(
        "announcements/",
        ResidentAnnouncementListView.as_view(),
        name="resident-announcements",
    ),
    path(
        "announcements/<uuid:announcement_id>/read/",
        ResidentAnnouncementReadView.as_view(),
        name="resident-announcement-read",
    ),
    path("payments/", ResidentPaymentsView.as_view(), name="resident-payments"),
    path(
        "maintenance-requests/",
        ResidentMaintenanceRequestsView.as_view(),
        name="resident-maintenance-requests",
    ),
    path(
        "maintenance-requests/<uuid:request_id>/feedback/",
        ResidentMaintenanceRequestFeedbackView.as_view(),
        name="resident-maintenance-request-feedback",
    ),
    path("documents/", ResidentDocumentsView.as_view(), name="resident-documents"),
    path(
        "documents/<uuid:document_id>/download/",
        ResidentDocumentDownloadView.as_view(),
        name="resident-document-download",
    ),
    path(
        "tenancies/<uuid:tenancy_id>/agreement-document/",
        ResidentAgreementDocumentView.as_view(),
        name="resident-agreement-document",
    ),
]
