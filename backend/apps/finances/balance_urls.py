from rest_framework.routers import DefaultRouter

from .views import BalanceViewSet


router = DefaultRouter()
router.register(r"", BalanceViewSet, basename="balance")

urlpatterns = router.urls
