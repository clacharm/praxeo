from django.urls import path, register_converter
from rest_framework.routers import SimpleRouter

from . import api


class Sha256Converter:
    regex = "[0-9a-f]{64}"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value


register_converter(Sha256Converter, "sha256")

router = SimpleRouter()
router.register("traces", api.TraceViewSet, basename="trace")

urlpatterns = [
    *router.urls,
    path("files/<sha256:sha>", api.FileView.as_view(), name="file"),
    path("files/<sha256:sha>/thumb/<int:size>", api.ThumbnailView.as_view(), name="file-thumbnail"),
]
