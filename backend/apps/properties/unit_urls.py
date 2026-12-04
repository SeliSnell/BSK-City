from rest_framework.routers import DefaultRouter
from .views import PropertyUnitViewSet

router = DefaultRouter()
router.register(r"", PropertyUnitViewSet, basename="property-unit")

urlpatterns = router.urls
