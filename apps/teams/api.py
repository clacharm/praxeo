from __future__ import annotations

import uuid
from typing import Any, cast

from django.db.models import QuerySet
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response

from apps.authz.api import ScopedModelViewSet
from apps.authz.scoping import scope_queryset
from apps.core.models import User
from apps.situations.models import Situation
from apps.traces.scopes import can_deposit

from .access import manages
from .models import Team, TeamMember
from .serializers import TeamOverviewSerializer, TeamSerializer, TeamStudentSerializer, TeamStudentsSerializer
from .services import add_members, dissolve, remove_member, without_team

SITUATION = OpenApiParameter("situation", OpenApiTypes.UUID, description="Situation")


@extend_schema_view(list=extend_schema(parameters=[SITUATION]))
class TeamViewSet(ScopedModelViewSet):
    """Équipes projet d'une situation : formées par ses étudiants, corrigées par son responsable et ses enseignants."""

    lookup_field = "uuid"
    serializer_class = TeamSerializer
    pagination_class = None
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def base_queryset(self) -> QuerySet[Any]:
        qs = Team.objects.select_related("situation").prefetch_related("members")
        if value := self.request.query_params.get("situation"):
            try:
                qs = qs.filter(situation=uuid.UUID(value))
            except ValueError:
                return qs.none()
        return qs

    def perform_destroy(self, instance: Team) -> None:
        dissolve(instance)

    def _team_data(self, team: Team) -> dict[str, Any]:
        team = Team.objects.prefetch_related("members").get(pk=team.pk)
        return dict(TeamSerializer(team, context=self.get_serializer_context()).data)

    @extend_schema(
        parameters=[OpenApiParameter("situation", OpenApiTypes.UUID, required=True)], responses=TeamOverviewSerializer
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def overview(self, request: Request) -> Response:
        """Les équipes de la situation, ses étudiants sans équipe, et ce que le lecteur peut faire."""
        user = cast(User, request.user)
        try:
            situation_id = uuid.UUID(request.query_params.get("situation", ""))
        except ValueError:
            raise NotFound from None
        situation = scope_queryset(user, Situation.objects.all()).filter(pk=situation_id).first()
        if situation is None or situation.is_personal:
            raise NotFound
        can_manage = manages(user, situation)
        student = can_deposit(user, situation)
        mine = TeamMember.objects.filter(situation=situation, student=user).values_list("team_id", flat=True).first()
        teams = self.get_queryset().filter(situation=situation)
        data = {
            "can_manage": can_manage,
            "can_create": can_manage or (student and mine is None),
            "my_team": mine,
            "teams": teams,
            "unassigned": without_team(situation) if can_manage or student else [],
        }
        return Response(TeamOverviewSerializer(data, context=self.get_serializer_context()).data)

    @extend_schema(request=TeamStudentsSerializer, responses=TeamSerializer)
    @action(detail=True, methods=["post"], url_path="add-members")
    def add_members(self, request: Request, uuid: str | None = None) -> Response:
        """Un membre ajoute des camarades du public ; l'équipe de la situation peut ajouter n'importe quel étudiant sans équipe."""
        team = self.get_object()
        payload = TeamStudentsSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        add_members(team, payload.validated_data["students"], cast(User, request.user))
        return Response(self._team_data(team))

    @extend_schema(
        request=TeamStudentSerializer,
        responses={
            200: TeamSerializer,
            204: OpenApiResponse(description="Dernier membre retiré : l'équipe n'existe plus."),
        },
    )
    @action(detail=True, methods=["post"], url_path="remove-member")
    def remove_member(self, request: Request, uuid: str | None = None) -> Response:
        """Un étudiant quitte son équipe ; l'équipe de la situation retire qui elle veut. Une équipe vide disparaît."""
        user = cast(User, request.user)
        team = self.get_object()
        payload = TeamStudentSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        student = payload.validated_data["student"]
        if student != user and not manages(user, team.situation):
            raise PermissionDenied("Vous ne pouvez retirer que vous-même de l'équipe.")
        if not remove_member(team, student):
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response(self._team_data(team))
