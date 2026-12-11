from __future__ import annotations

import uuid
from typing import Any, cast

from django.db import transaction
from django.db.models import QuerySet
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.authz.api import ScopedViewSet
from apps.core.models import User

from .models import Connector, SyncRun
from .scodoc.sync import SyncAlreadyRunning, start_run
from .serializers import ConnectorSerializer, SyncRequestSerializer, SyncRunSerializer
from .tasks import run_sync


class ConnectorViewSet(ScopedViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    """Connecteurs ScoDoc des départements dirigés. Lancer une synchronisation : directeur des études."""

    lookup_field = "uuid"
    serializer_class = ConnectorSerializer
    pagination_class = None

    def base_queryset(self) -> QuerySet[Any]:
        return Connector.objects.select_related("department")

    @extend_schema(request=SyncRequestSerializer, responses={202: SyncRunSerializer})
    @action(detail=True, methods=["post"])
    def sync(self, request: Request, uuid: str | None = None) -> Response:
        connector = self.get_object()  # 404 hors périmètre, 403 sans droit (ScopedPermission)
        if not connector.enabled:
            return Response({"detail": "Ce connecteur est désactivé."}, status=status.HTTP_400_BAD_REQUEST)
        params = SyncRequestSerializer(data=request.data)
        params.is_valid(raise_exception=True)
        try:
            run = start_run(connector, user=cast(User, request.user), dry_run=params.validated_data["dry_run"])
        except SyncAlreadyRunning as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        transaction.on_commit(lambda: run_sync.enqueue(str(run.uuid)))
        return Response(SyncRunSerializer(run).data, status=status.HTTP_202_ACCEPTED)


@extend_schema_view(
    list=extend_schema(parameters=[OpenApiParameter("connector", OpenApiTypes.UUID, description="Connecteur")])
)
class SyncRunViewSet(ScopedViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    """Historique des synchronisations (lecture seule)."""

    lookup_field = "uuid"
    serializer_class = SyncRunSerializer

    def base_queryset(self) -> QuerySet[Any]:
        qs = SyncRun.objects.select_related("triggered_by")
        if value := self.request.query_params.get("connector"):
            try:
                qs = qs.filter(connector=uuid.UUID(value))
            except ValueError:
                return qs.none()
        return qs
