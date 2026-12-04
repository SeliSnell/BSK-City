from rest_framework.routers import DefaultRouter
from .views import TenancyViewSet, TenancyDocumentViewSet


router = DefaultRouter()
router.register(r"", TenancyViewSet, basename="tenancy")

document_router = DefaultRouter()
document_router.register(r"", TenancyDocumentViewSet, basename="tenancy-document")

urlpatterns = router.urls
