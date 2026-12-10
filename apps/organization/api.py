from __future__ import annotations

import uuid
from typing import Any, cast

from django.db.models import Prefetch, QuerySet
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authz.api import ScopedViewSet
from apps.authz.models import RoleAssignment
from apps.authz.roles import Role
from apps.core.models import Department, User

from .importer import MAX_BYTES, ImportFileError, import_students
from .models import Enrollment, Group, Semester
from .serializers import (
    EnrollmentSerializer,
    ImportReportSerializer,
    SemesterSerializer,
    StudentImportRequestSerializer,
)


class SemesterViewSet(ScopedViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    """Semestres visibles, avec leurs groupes (lecture seule)."""

    lookup_field = "uuid"
    serializer_class = SemesterSerializer

    def base_queryset(self) -> QuerySet[Any]:
        return Semester.objects.select_related("department", "academic_year").prefetch_related(
            Prefetch("groups", queryset=Group.objects.order_by("kind", "name"))
        )


class EnrollmentPagination(PageNumberPagination):
    page_size = 500  # une promotion entière tient sur une page


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("semester", OpenApiTypes.UUID, description="Semestre"),
            OpenApiParameter("student", OpenApiTypes.UUID, description="Étudiant (uuid)"),
            OpenApiParameter("status", str, enum=Enrollment.Status.values, description="Statut"),
        ]
    )
)
class EnrollmentViewSet(ScopedViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    """Inscriptions visibles (lecture seule). Le NIP n'est jamais exposé."""

    lookup_field = "uuid"
    serializer_class = EnrollmentSerializer
    pagination_class = EnrollmentPagination

    def base_queryset(self) -> QuerySet[Any]:
        qs = Enrollment.objects.select_related("student", "track", "semester__academic_year").prefetch_related(
            Prefetch("groups", queryset=Group.objects.order_by("kind", "name"))
        )
        params = self.request.query_params
        for name, field in (("semester", "semester"), ("student", "student__uuid")):
            if value := params.get(name):
                try:
                    qs = qs.filter(**{field: uuid.UUID(value)})
                except ValueError:  # identifiant mal formé : aucun résultat
                    return qs.none()
        if (state := params.get("status")) in Enrollment.Status.values:
            qs = qs.filter(status=state)
        return qs


class StudentImportView(APIView):
    """Import CSV des étudiants d'un département, réservé à son directeur des études."""

    parser_classes = [MultiPartParser]

    @extend_schema(request=StudentImportRequestSerializer, responses=ImportReportSerializer)
    def post(self, request: Request, code: str) -> Response:
        user = cast(User, request.user)
        department = Department.objects.filter(code=code).first()
        roles = RoleAssignment.objects.active().filter(user=user, department=department)
        # Hors du département : on ne révèle rien (404), comme pour un objet hors périmètre.
        if department is None or not roles.exists():
            raise NotFound()
        if not roles.filter(role=Role.DIRECTOR).exists():
            raise PermissionDenied("L'import des étudiants est réservé au directeur des études.")

        params = StudentImportRequestSerializer(data=request.data)
        params.is_valid(raise_exception=True)
        upload = params.validated_data["file"]
        if upload.size > MAX_BYTES:
            return Response({"detail": "Fichier trop volumineux (2 Mo au plus)."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            report = import_students(
                upload.read(),
                department,
                params.validated_data["academic_year"],
                programme_version=params.validated_data.get("programme_version") or None,
                dry_run=params.validated_data["dry_run"],
                archive_missing=params.validated_data["archive_missing"],
            )
        except ImportFileError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ImportReportSerializer(report).data)
