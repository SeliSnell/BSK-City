from rest_framework.routers import DefaultRouter
from .views import TenancyDocumentViewSet

router = DefaultRouter()
router.register(r"", TenancyDocumentViewSet, basename="tenancy-document")

urlpatterns = router.urls
