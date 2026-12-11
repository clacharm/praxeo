from __future__ import annotations

import uuid
from typing import Any

from django.db.models import QuerySet
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view

from apps.authz.api import ScopedModelViewSet

from .models import Task
from .serializers import TaskSerializer


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("situation", OpenApiTypes.UUID, description="Situation"),
            OpenApiParameter("student", OpenApiTypes.UUID, description="Étudiant (uuid)"),
        ]
    )
)
class TaskViewSet(ScopedModelViewSet):
    """Tâches du carnet de suivi : l'étudiant les crée et les déplace ; l'équipe de la situation les lit."""

    lookup_field = "uuid"
    serializer_class = TaskSerializer
    pagination_class = None  # un carnet tient sur une page
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def base_queryset(self) -> QuerySet[Any]:
        qs = Task.objects.select_related("situation", "owner").prefetch_related("traces")
        params = self.request.query_params
        for name, field in (("situation", "situation"), ("student", "owner__uuid")):
            if value := params.get(name):
                try:
                    qs = qs.filter(**{field: uuid.UUID(value)})
                except ValueError:  # identifiant mal formé : aucun résultat
                    return qs.none()
        return qs
