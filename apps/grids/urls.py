from rest_framework.routers import SimpleRouter

from .api import GridVersionViewSet, GridViewSet

router = SimpleRouter()
router.register("grids", GridViewSet, basename="grid")
router.register("grid-versions", GridVersionViewSet, basename="grid-version")

urlpatterns = router.urls
