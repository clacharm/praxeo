from __future__ import annotations

from typing import Any

from django.db.models import Prefetch, QuerySet
from rest_framework import mixins
from rest_framework.serializers import BaseSerializer

from apps.authz.api import ScopedViewSet

from .models import Competence, Level, Programme
from .serializers import ProgrammeSerializer, ProgrammeSummarySerializer


class ProgrammeViewSet(ScopedViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    """Référentiels de compétences (lecture seule)."""

    lookup_field = "uuid"

    def base_queryset(self) -> QuerySet[Any]:
        qs = Programme.objects.all()
        if self.action == "retrieve":
            levels = Level.objects.prefetch_related("outcomes")
            competences = Competence.objects.select_related("track").prefetch_related(
                "components", Prefetch("levels", queryset=levels)
            )
            qs = qs.prefetch_related("tracks", Prefetch("competences", queryset=competences))
        return qs

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        return ProgrammeSerializer if self.action == "retrieve" else ProgrammeSummarySerializer
