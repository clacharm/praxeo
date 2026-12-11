from rest_framework.routers import SimpleRouter

from .api import ConnectorViewSet, SyncRunViewSet

router = SimpleRouter()
router.register("connectors", ConnectorViewSet, basename="connector")
router.register("sync-runs", SyncRunViewSet, basename="sync-run")

urlpatterns = router.urls
