from __future__ import annotations

import uuid
from typing import Any, cast

from django.db import transaction
from django.db.models import QuerySet
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.authz.api import ScopedModelViewSet
from apps.core.models import User

from .boards import board_q
from .models import Task
from .serializers import FreezePlanSerializer, TaskMoveSerializer, TaskSerializer
from .services import freeze_plan, place


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("situation", OpenApiTypes.UUID, description="Situation"),
            OpenApiParameter("student", OpenApiTypes.UUID, description="Étudiant (uuid)"),
        ]
    )
)
class TaskViewSet(ScopedModelViewSet):
    """Tâches du carnet : l'étudiant (ou chaque membre de son équipe) les crée et les déplace ; l'équipe de la SAÉ les lit."""

    lookup_field = "uuid"
    serializer_class = TaskSerializer
    pagination_class = None  # un carnet tient sur une page
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def base_queryset(self) -> QuerySet[Any]:
        qs = Task.objects.select_related("situation", "owner", "team").prefetch_related("traces__owner", "assignees")
        params = self.request.query_params
        try:
            situation = uuid.UUID(params["situation"]) if params.get("situation") else None
            student_id = uuid.UUID(params["student"]) if params.get("student") else None
        except ValueError:  # identifiant mal formé : aucun résultat
            return qs.none()
        user = cast(User, self.request.user)
        student = (
            User.objects.filter(uuid=student_id).first()
            if student_id
            else (user if getattr(user, "is_student", False) else None)
        )
        if student_id and student is None:
            return qs.none()
        if situation is not None and student is not None:
            # Le tableau de l'étudiant : celui de son équipe s'il en a une, sinon son carnet.
            return qs.filter(board_q(student, situation))
        if situation is not None:
            qs = qs.filter(situation=situation)
        if student_id:
            qs = qs.filter(owner=student)
        return qs

    @extend_schema(request=TaskMoveSerializer, responses=TaskSerializer(many=True))
    @action(detail=True, methods=["post"])
    def move(self, request: Request, uuid: str | None = None) -> Response:
        """Pose la carte dans une colonne, à un rang donné ; renvoie la colonne d'arrivée renumérotée.

        Changer de colonne suit les règles des dates réelles d'une modification ordinaire.
        """
        task = self.get_object()
        move = TaskMoveSerializer(data=request.data)
        move.is_valid(raise_exception=True)
        context = self.get_serializer_context()
        with transaction.atomic():
            if move.validated_data["status"] != task.status:
                update = TaskSerializer(
                    task, data={"status": move.validated_data["status"]}, partial=True, context=context
                )
                update.is_valid(raise_exception=True)
                task = update.save()
            column = place(task, move.validated_data["position"])
        return Response(TaskSerializer(column, many=True, context=context).data)

    @extend_schema(request=FreezePlanSerializer, responses=TaskSerializer(many=True))
    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])  # l'étudiant, pour ses tâches
    def freeze(self, request: Request) -> Response:
        """L'étudiant fige son planning initial dans la situation : le prévu de chaque tâche est recopié, une fois."""
        serializer = FreezePlanSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        situation = serializer.validated_data["situation"]
        freeze_plan(cast(User, request.user), situation)
        tasks = self.get_queryset().filter(board_q(request.user, situation))
        return Response(TaskSerializer(tasks, many=True, context=self.get_serializer_context()).data)
