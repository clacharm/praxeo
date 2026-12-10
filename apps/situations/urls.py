from rest_framework.routers import SimpleRouter

from .api import SituationViewSet

router = SimpleRouter()
router.register("situations", SituationViewSet, basename="situation")

urlpatterns = router.urls
