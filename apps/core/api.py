"""API de l'application core."""

from __future__ import annotations

from typing import cast

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .serializers import MeSerializer


class MeView(APIView):
    """Utilisateur connecté."""

    @extend_schema(responses=MeSerializer)
    def get(self, request: Request) -> Response:
        # Permission par défaut IsAuthenticated : l'utilisateur n'est jamais anonyme ici.
        return Response(MeSerializer(cast(User, request.user), context={"request": request}).data)
