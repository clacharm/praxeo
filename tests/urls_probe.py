"""Routes de test : une vue sans permission explicite, pour vérifier le refus par défaut."""

from __future__ import annotations

from django.urls import include, path
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class ProbeView(APIView):
    """Vue de test sans ``permission_classes`` : hérite du réglage par défaut de DRF."""

    def get(self, request: Request) -> Response:
        return Response({"ok": True})


urlpatterns = [
    path("", include("config.urls")),
    path("probe/", ProbeView.as_view()),
]
