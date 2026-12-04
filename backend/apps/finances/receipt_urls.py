from rest_framework.routers import DefaultRouter

from .views import PaymentReceiptViewSet


router = DefaultRouter()
router.register(r"", PaymentReceiptViewSet, basename="receipt")

urlpatterns = router.urls
