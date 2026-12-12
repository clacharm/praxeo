from rest_framework.routers import SimpleRouter

from .api import FinalPortfolioViewSet, FinalRequestViewSet

router = SimpleRouter()
router.register("final-requests", FinalRequestViewSet, basename="final-request")
router.register("finals", FinalPortfolioViewSet, basename="final")

urlpatterns = router.urls
