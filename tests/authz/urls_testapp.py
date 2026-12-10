from django.urls import include, path
from rest_framework.routers import SimpleRouter

from tests.authz.testapp.api import ScopedThingViewSet

router = SimpleRouter()
router.register("things", ScopedThingViewSet, basename="thing")

urlpatterns = [
    path("api/v1/", include(router.urls)),
    path("", include("config.urls")),
]
