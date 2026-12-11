from __future__ import annotations

import uuid
from typing import Any

from django.db import transaction
from django.db.models import QuerySet
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from apps.authz.api import ScopedModelViewSet
from apps.authz.models import RoleAssignment
from apps.authz.roles import Role, ScopeType
from apps.core.models import User

from .models import Situation
from .scopes import reaching
from .serializers import SituationSerializer, TeachersSerializer, TeachersWriteSerializer


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("kind", str, enum=Situation.Kind.values, description="Type"),
            OpenApiParameter("origin", str, enum=Situation.Origin.values, description="Origine"),
            OpenApiParameter("semester", OpenApiTypes.UUID, description="Semestre"),
            OpenApiParameter("student", OpenApiTypes.UUID, description="Étudiant propriétaire (uuid)"),
            OpenApiParameter(
                "audience_of", OpenApiTypes.UUID, description="Situations suivies par cet étudiant (uuid)"
            ),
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
        if value := params.get("audience_of"):
            try:
                student = User.objects.filter(uuid=uuid.UUID(value)).first()
            except ValueError:
                return qs.none()
            qs = qs.filter(reaching(student)) if student else qs.none()
        return qs

    def _teacher_roles(self, situation: Situation) -> Any:
        return RoleAssignment.objects.filter(
            role=Role.SITUATION_TEACHER,
            scope_type=ScopeType.SITUATION,
            scope_id=situation.pk,
            department=situation.department_id,
        )

    def _teachers_payload(self, situation: Situation) -> dict[str, Any]:
        user = self.request.user
        teachers = User.objects.filter(pk__in=self._teacher_roles(situation).active().values("user")).order_by(
            "last_name", "first_name"
        )
        candidates = User.objects.none()
        if user.has_perm("situations.change_situation", situation):
            colleagues = RoleAssignment.objects.active().filter(department=situation.department_id).values("user")
            candidates = (
                User.objects.filter(pk__in=colleagues, is_active=True)
                .exclude(pk__in=teachers.values("pk"))
                .order_by("last_name", "first_name")
            )
        return {"teachers": teachers, "candidates": candidates}

    @extend_schema(responses=TeachersSerializer)
    @action(detail=True, methods=["get"], url_path="teachers")
    def teachers(self, request: Request, uuid: str | None = None) -> Response:
        """Enseignants de la situation (rôle « enseignant de la situation »). Réservé au personnel."""
        situation = self.get_object()
        if request.user.is_student or situation.is_personal:  # type: ignore[union-attr]
            raise PermissionDenied("Réservé à l'équipe pédagogique, pour une situation institutionnelle.")
        return Response(TeachersSerializer(self._teachers_payload(situation)).data)

    @extend_schema(request=TeachersWriteSerializer, responses=TeachersSerializer)
    @teachers.mapping.put
    def set_teachers(self, request: Request, uuid: str | None = None) -> Response:
        """L'architecte (qui peut modifier la situation) fixe la liste de ses enseignants, parmi ses collègues."""
        situation = self.get_object()  # PUT : la règle « change_situation » est vérifiée sur l'objet
        if situation.is_personal:
            raise PermissionDenied("Une situation personnelle n'a pas d'équipe enseignante.")
        payload = TeachersWriteSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        wanted = set(payload.validated_data["teachers"])
        colleagues = RoleAssignment.objects.active().filter(department=situation.department_id).values("user")
        chosen = list(User.objects.filter(uuid__in=wanted, pk__in=colleagues, is_active=True))
        if len(chosen) != len(wanted):
            raise ValidationError({"teachers": "Chaque enseignant doit avoir un rôle dans le département."})
        with transaction.atomic():
            roles = self._teacher_roles(situation)
            roles.exclude(user__in=chosen).delete()
            present = set(roles.values_list("user_id", flat=True))
            RoleAssignment.objects.bulk_create(
                [
                    RoleAssignment(
                        user=u,
                        role=Role.SITUATION_TEACHER,
                        department_id=situation.department_id,
                        scope_type=ScopeType.SITUATION,
                        scope_id=situation.pk,
                    )
                    for u in chosen
                    if u.pk not in present
                ]
            )
        return Response(TeachersSerializer(self._teachers_payload(situation)).data)

    def perform_destroy(self, instance: Situation) -> None:
        from apps.traces.models import Trace

        traces = Trace.objects.filter(situation=instance)
        if traces.alive().exists():
            raise ValidationError("Cette situation contient des traces : supprimez-les ou déplacez-les d'abord.")
        with transaction.atomic():
            traces.delete()  # traces déjà supprimées (suppression douce) : elles partent avec la situation
            instance.delete()
