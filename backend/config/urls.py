from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from common.responses import success_response


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    """Basic platform health check endpoint."""
    return success_response(
        message="BSK City Property Management API is operational",
        data={
            "status": "healthy",
            "version": "v1",
            "environment": "development" if settings.DEBUG else "production",
        }
    )


urlpatterns = [
    path("admin/", admin.site.urls),
    # Base API v1 endpoints
    path("api/v1/health/", health_check, name="api-health-check"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/organizations/", include("apps.organizations.urls")),
    path("api/v1/estates/", include("apps.properties.urls")),
    path("api/v1/buildings/", include("apps.properties.building_urls")),
    path("api/v1/properties/", include("apps.properties.property_urls")),
    path("api/v1/units/", include("apps.properties.unit_urls")),
    path("api/v1/property-files/", include("apps.properties.property_file_urls")),
    path("api/v1/owners/", include("apps.ownership.urls")),
    path("api/v1/tenants/", include("apps.tenants.urls")),
    path("api/v1/resident/", include("apps.tenants.resident_urls")),
    path("api/v1/occupants/", include("apps.tenants.occupant_urls")),
    path("api/v1/tenancies/", include("apps.tenancies.urls")),
    path("api/v1/tenancy-documents/", include("apps.tenancies.document_urls")),
    path("api/v1/contractors/", include("apps.maintenance.contractor_urls")),
    path("api/v1/maintenance/", include("apps.maintenance.urls")),
    path("api/v1/communications/", include("apps.communications.urls")),
    path("api/v1/notifications/", include("apps.communications.notification_urls")),
    path("api/v1/charges/", include("apps.finances.urls")),
    path("api/v1/payments/", include("apps.finances.payment_urls")),
    path("api/v1/payment-allocations/", include("apps.finances.allocation_urls")),
    path("api/v1/balances/", include("apps.finances.balance_urls")),
    path("api/v1/receipts/", include("apps.finances.receipt_urls")),
    path("api/v1/reports/", include("apps.reports.urls")),
    path("api/v1/inspections/", include("apps.inspections.urls")),
    # Additional domain routes will be mounted under /api/v1/:
    # path("api/v1/listings/", include("apps.listings.urls")),
    # path("api/v1/reports/", include("apps.reports.urls")),
    # path("api/v1/audit/", include("apps.audit.urls")),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
