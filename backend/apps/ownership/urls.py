from rest_framework.routers import DefaultRouter
from .views import (
    PropertyManagementAssignmentViewSet,
    PropertyOwnerViewSet,
    PropertyOwnershipViewSet,
)

router = DefaultRouter()
router.register(r"ownerships", PropertyOwnershipViewSet, basename="property-ownership")
router.register(
    r"management-assignments",
    PropertyManagementAssignmentViewSet,
    basename="property-management-assignment",
)
router.register(r"", PropertyOwnerViewSet, basename="property-owner")

urlpatterns = router.urls
