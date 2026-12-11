from __future__ import annotations

import uuid
from typing import Any

from django.db import transaction
from django.db.models import QuerySet
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework.exceptions import ValidationError

from apps.authz.api import ScopedModelViewSet

from .models import Situation
from .serializers import SituationSerializer


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("kind", str, enum=Situation.Kind.values, description="Type"),
            OpenApiParameter("origin", str, enum=Situation.Origin.values, description="Origine"),
            OpenApiParameter("semester", OpenApiTypes.UUID, description="Semestre"),
            OpenApiParameter("student", OpenApiTypes.UUID, description="Étudiant propriétaire (uuid)"),
        ]
    )
)
class SituationViewSet(ScopedModelViewSet):
    """Situations visibles : institutionnelles de mes semestres ou de mon département, personnelles."""

    lookup_field = "uuid"
    serializer_class = SituationSerializer

    def base_queryset(self) -> QuerySet[Any]:
        qs = Situation.objects.select_related(
            "department", "semester__academic_year", "semester__programme", "owner"
        ).prefetch_related("targeted_outcomes", "professional_situations", "audience_groups", "audience_students")
        params = self.request.query_params
        if (kind := params.get("kind")) in Situation.Kind.values:
            qs = qs.filter(kind=kind)
        if (origin := params.get("origin")) in Situation.Origin.values:
            qs = qs.filter(origin=origin)
        for name, field in (("semester", "semester"), ("student", "owner__uuid")):
            if value := params.get(name):
                try:
                    qs = qs.filter(**{field: uuid.UUID(value)})
                except ValueError:  # identifiant mal formé : aucun résultat
                    return qs.none()
        return qs

    def perform_destroy(self, instance: Situation) -> None:
        from apps.traces.models import Trace

        traces = Trace.objects.filter(situation=instance)
        if traces.alive().exists():
            raise ValidationError("Cette situation contient des traces : supprimez-les ou déplacez-les d'abord.")
        with transaction.atomic():
            traces.delete()  # traces déjà supprimées (suppression douce) : elles partent avec la situation
            instance.delete()
