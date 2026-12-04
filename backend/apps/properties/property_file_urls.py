from rest_framework.routers import DefaultRouter
from .views import PropertyFileViewSet

router = DefaultRouter()
router.register(r"", PropertyFileViewSet, basename="property-file")

urlpatterns = router.urls
