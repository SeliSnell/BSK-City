from rest_framework.routers import DefaultRouter

from .views import PaymentAllocationViewSet


router = DefaultRouter()
router.register(r"", PaymentAllocationViewSet, basename="payment-allocation")

urlpatterns = router.urls
