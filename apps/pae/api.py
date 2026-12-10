"""PAÉ (lecture) et preuves (lecture et écriture par l'étudiant)."""

from __future__ import annotations

import uuid
from typing import Any, cast

from django.db.models import Prefetch, Q, QuerySet
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from apps.authz.api import ScopedModelViewSet, ScopedViewSet
from apps.authz.models import RoleAssignment
from apps.core.models import User
from apps.traces.models import TraceFile

from .models import Portfolio, Proof
from .serializers import (
    PortfolioDetailSerializer,
    PortfolioSerializer,
    ProofCreateSerializer,
    ProofSerializer,
    ProofUpdateSerializer,
)
from .services import ensure_portfolios


def _proofs_prefetch() -> Prefetch[Any]:
    return Prefetch(
        "proofs",
        queryset=Proof.objects.select_related("trace").prefetch_related("outcomes"),
    )


@extend_schema_view(
    list=extend_schema(parameters=[OpenApiParameter("student", OpenApiTypes.UUID, description="Étudiant (uuid)")]),
    retrieve=extend_schema(responses=PortfolioDetailSerializer),
)
class PortfolioViewSet(ScopedViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    """PAÉ : un par compétence ouverte. La liste ouvre les PAÉ manquants de l'étudiant consulté."""

    lookup_field = "uuid"

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        return PortfolioDetailSerializer if self.action == "retrieve" else PortfolioSerializer

    def base_queryset(self) -> QuerySet[Any]:
        qs = Portfolio.objects.select_related("student", "competence").prefetch_related(
            _proofs_prefetch(), "competence__components"
        )
        if value := self.request.query_params.get("student"):
            try:
                qs = qs.filter(student__uuid=uuid.UUID(value))
            except ValueError:  # identifiant mal formé : aucun résultat
                return qs.none()
        return qs

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        self._open_portfolios(request)
        return super().list(request, *args, **kwargs)

    def _open_portfolios(self, request: Request) -> None:
        """Ouvre les PAÉ de l'étudiant consulté : soi-même, ou un étudiant inscrit dans un département
        où l'on a un rôle. Ouvrir ne révèle rien : la liste reste bornée par le périmètre."""
        user = cast(User, request.user)
        value = request.query_params.get("student")
        if value is None:
            if user.is_student:
                ensure_portfolios(user)
            return
        try:
            student_uuid = uuid.UUID(value)
        except ValueError:
            return
        departments = RoleAssignment.objects.active().filter(user=user).values("department")
        student = (
            User.objects.filter(uuid=student_uuid, student_number__isnull=False)
            .filter(Q(pk=user.pk) | Q(enrollments__semester__department__in=departments))
            .first()
        )
        if student is not None:
            ensure_portfolios(student)


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("portfolio", OpenApiTypes.UUID, description="PAÉ"),
            OpenApiParameter("trace", OpenApiTypes.UUID, description="Trace"),
            OpenApiParameter("situation", OpenApiTypes.UUID, description="Situation de la trace"),
        ]
    ),
    create=extend_schema(request=ProofCreateSerializer, responses={201: ProofSerializer}),
    partial_update=extend_schema(request=ProofUpdateSerializer, responses=ProofSerializer),
)
class ProofViewSet(ScopedModelViewSet):
    """Preuves : usage d'une trace dans un PAÉ, avec ses AC et son analyse « prouver »."""

    lookup_field = "uuid"
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        if self.action == "create":
            return ProofCreateSerializer
        if self.action == "partial_update":
            return ProofUpdateSerializer
        return ProofSerializer

    def base_queryset(self) -> QuerySet[Any]:
        qs = Proof.objects.select_related("portfolio__competence", "trace__situation", "trace__owner").prefetch_related(
            "outcomes__level",
            "components",
            Prefetch("trace__files", queryset=TraceFile.objects.select_related("stored_file")),
        )
        params = self.request.query_params
        for name, field in (("portfolio", "portfolio"), ("trace", "trace"), ("situation", "trace__situation")):
            if value := params.get(name):
                try:
                    qs = qs.filter(**{field: uuid.UUID(value)})
                except ValueError:  # identifiant mal formé : aucun résultat
                    return qs.none()
        return qs
