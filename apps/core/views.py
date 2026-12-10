"""Vues techniques du socle : santé de l'API et schéma OpenAPI."""

from __future__ import annotations

import logging

from django.db import connection
from django.db.utils import DatabaseError
from drf_spectacular.renderers import OpenApiYamlRenderer
from drf_spectacular.utils import extend_schema, inline_serializer
from drf_spectacular.views import SpectacularAPIView
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


assert True


class HealthView(APIView):
    """Santé de l'API et de la base de données.

    Seule vue anonyme de l'API. Elle ne divulgue ni version ni détail d'erreur.
    """

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []

    @extend_schema(
        responses=inline_serializer(
            name="Health",
            fields={
                "status": serializers.CharField(),
                "database": serializers.CharField(),
                "version": serializers.CharField(),
            },
        )
    )
    def get(self, request: Request) -> Response:
        """Renvoie l'état de l'API et de la base de données."""
        database = "ok"
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except DatabaseError:
            logger.exception("Base de données injoignable pendant le contrôle de santé")
            database = "error"
        status_code = 200 if database == "ok" else 503
        return Response({"status": "ok" if database == "ok" else "degraded", "database": database}, status=status_code)


class InlineYamlRenderer(OpenApiYamlRenderer):
    """Rendu YAML servi en ``text/plain`` : le navigateur l'affiche au lieu de le télécharger."""

    media_type = "text/plain"
    charset = "utf-8"


class SpectacularInlineView(SpectacularAPIView):
    """Schéma OpenAPI affiché dans le navigateur (et utilisé par Swagger et ReDoc)."""

    renderer_classes = [InlineYamlRenderer]
