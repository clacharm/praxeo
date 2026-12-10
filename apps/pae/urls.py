from rest_framework.routers import SimpleRouter

from . import api

router = SimpleRouter()
router.register("portfolios", api.PortfolioViewSet, basename="portfolio")
router.register("proofs", api.ProofViewSet, basename="proof")
router.register("assessments", api.AssessmentViewSet, basename="assessment")
router.register("positionings", api.PositioningViewSet, basename="positioning")
router.register("regressions", api.RegressionViewSet, basename="regression")

urlpatterns = router.urls
