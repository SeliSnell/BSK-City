from rest_framework.routers import DefaultRouter
from .views import OrganizationMembershipViewSet, OrganizationViewSet

router = DefaultRouter()
router.register(r"memberships", OrganizationMembershipViewSet, basename="membership")
router.register(r"", OrganizationViewSet, basename="organization")

urlpatterns = router.urls
