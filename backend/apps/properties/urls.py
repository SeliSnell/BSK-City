from rest_framework.routers import DefaultRouter
from .views import EstateViewSet

router = DefaultRouter()
router.register(r"", EstateViewSet, basename="estate")

urlpatterns = router.urls
