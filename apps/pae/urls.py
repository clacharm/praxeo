from rest_framework.routers import SimpleRouter

from . import api

router = SimpleRouter()
router.register("portfolios", api.PortfolioViewSet, basename="portfolio")
router.register("proofs", api.ProofViewSet, basename="proof")

urlpatterns = router.urls
