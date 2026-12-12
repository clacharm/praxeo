"""PAÉ (lecture) et preuves (lecture et écriture par l'étudiant)."""

from __future__ import annotations

import uuid
from typing import Any, cast

from django.db.models import Count, Exists, F, Func, IntegerField, OuterRef, Prefetch, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from apps.authz.api import ScopedModelViewSet, ScopedViewSet
from apps.authz.models import RoleAssignment
from apps.authz.roles import Role
from apps.authz.rules import is_director_of
from apps.authz.scoping import scope_queryset
from apps.core.models import User
from apps.organization.models import Enrollment
from apps.situations.audience import situation_students
from apps.situations.models import Situation
from apps.situations.rules import teaches_situation
from apps.traces.models import Trace, TraceFile
from apps.traces.serializers import TraceOwnerSerializer

from .assessment import decide_regression, has_role_with, publish
from .assessment_serializers import (
    AssessmentSerializer,
    AssessmentWriteSerializer,
    FilmSerializer,
    PositioningSerializer,
    PublishSerializer,
    RegressionDecisionSerializer,
    RegressionSerializer,
    RosterEntrySerializer,
)
from .export import FORMATS, render_portfolio
from .film import build_film
from .models import (
    Assessment,
    ImprovementAxis,
    OutcomeAssessment,
    Portfolio,
    Positioning,
    Proof,
    ProofTrace,
    RegressionDecision,
)
from .pdf import PdfUnavailable
from .proofs import in_review_team, my_group_students, review, reviewable, revoke, submit, withdraw
from .serializers import (
    PortfolioDetailSerializer,
    PortfolioSerializer,
    ProofCreateSerializer,
    ProofHistoryEntrySerializer,
    ProofSerializer,
    ProofUpdateSerializer,
    ReviewSerializer,
    RevokeSerializer,
)
from .services import ensure_portfolios


def _proofs_prefetch() -> Prefetch[Any]:
    return Prefetch(
        "proofs",
        queryset=Proof.objects.prefetch_related("outcomes", "links__trace"),
    )


def _count(qs: QuerySet[Any]) -> Coalesce:
    """Nombre de lignes d'une sous-requête corrélée, 0 si aucune."""
    counted = qs.order_by().annotate(n=Func(F("pk"), function="COUNT")).values("n")[:1]
    return Coalesce(Subquery(counted, output_field=IntegerField()), 0)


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

    @extend_schema(
        parameters=[
            OpenApiParameter("as", str, enum=[*FORMATS], default="html", description="Format : html, markdown ou pdf")
        ],
        responses={
            (200, "text/html"): OpenApiTypes.STR,
            (200, "text/markdown"): OpenApiTypes.STR,
            (200, "application/pdf"): OpenApiTypes.BINARY,
            (503, "application/json"): OpenApiTypes.OBJECT,
        },
    )
    @action(detail=True, methods=["get"])
    def export(self, request: Request, uuid: str | None = None) -> HttpResponse | Response:
        """Le PAÉ tel qu'il est, en document autonome à télécharger (HTML, Markdown ou PDF)."""
        kind = request.query_params.get("as", "html")
        if kind not in FORMATS:
            raise ValidationError({"as": f"Format inconnu : choisir parmi {', '.join(FORMATS)}."})
        try:
            content, content_type, filename = render_portfolio(self.get_object(), kind)
        except PdfUnavailable as error:
            return Response({"detail": str(error)}, status=503)
        response = HttpResponse(content, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response["X-Content-Type-Options"] = "nosniff"
        return response


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("portfolio", OpenApiTypes.UUID, description="PAÉ"),
            OpenApiParameter("trace", OpenApiTypes.UUID, description="Trace"),
            OpenApiParameter("situation", OpenApiTypes.UUID, description="Situation de l'une des traces"),
            OpenApiParameter("state", OpenApiTypes.STR, enum=Proof.State.values, description="État dans le circuit"),
            OpenApiParameter(
                "followed", OpenApiTypes.BOOL, description="Étudiants des groupes cochés dans « Mes groupes »"
            ),
            OpenApiParameter("reviewable", OpenApiTypes.BOOL, description="Preuves que je peux valider"),
        ]
    ),
    create=extend_schema(request=ProofCreateSerializer, responses={201: ProofSerializer}),
    partial_update=extend_schema(request=ProofUpdateSerializer, responses=ProofSerializer),
)
class ProofViewSet(ScopedModelViewSet):
    """Preuves : une ou plusieurs traces dans un PAÉ, avec leurs AC et l'analyse « prouver ».
    L'étudiant les soumet ; un enseignant d'une SAÉ de leurs traces les valide ou les renvoie."""

    lookup_field = "uuid"
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        if self.action == "create":
            return ProofCreateSerializer
        if self.action == "partial_update":
            return ProofUpdateSerializer
        return ProofSerializer

    def base_queryset(self) -> QuerySet[Any]:
        links = ProofTrace.objects.select_related("trace__situation", "trace__owner").prefetch_related(
            Prefetch("trace__files", queryset=TraceFile.objects.select_related("stored_file")),
            "trace__outcomes",
            "trace__components",
            "trace__professional_situations",
            "trace__proofs__portfolio__competence",
        )
        user = cast(User, self.request.user)
        qs = (
            Proof.objects.select_related("portfolio__competence", "portfolio__student")
            .prefetch_related("outcomes__level", "components", Prefetch("links", queryset=links), "events__actor")
            .annotate(in_review_team=in_review_team(user))
        )
        params = self.request.query_params
        filters = {"portfolio": "portfolio", "trace": "links__trace", "situation": "links__trace__situation"}
        for name, field in filters.items():
            if value := params.get(name):
                try:
                    wanted = uuid.UUID(value)
                except ValueError:  # identifiant mal formé : aucun résultat
                    return qs.none()
                if name == "portfolio":
                    qs = qs.filter(portfolio=wanted)
                else:  # une des traces de la preuve
                    qs = qs.filter(Exists(Proof.objects.filter(pk=OuterRef("pk"), **{field: wanted})))
        if (state := params.get("state")) in Proof.State.values:
            qs = qs.filter(state=state)
        if params.get("followed") == "true":
            qs = qs.filter(portfolio__student__in=my_group_students(user))
        if params.get("reviewable") == "true":
            qs = qs.filter(reviewable(user))
        if any(params.get(name) for name in ("state", "followed", "reviewable")):  # file d'examen : récentes d'abord
            qs = qs.order_by(F("state_changed_at").desc(nulls_last=True), "-updated_at")
        return qs

    def _answer(self, proof: Proof) -> Response:
        fresh = self.get_queryset().get(pk=proof.pk)
        return Response(ProofSerializer(fresh, context=self.get_serializer_context()).data)

    @extend_schema(request=None, responses=ProofSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])  # droits vérifiés par le circuit
    def submit(self, request: Request, uuid: str) -> Response:
        """L'étudiant soumet sa preuve complète ; elle est figée jusqu'à la décision."""
        return self._answer(submit(self.get_object(), cast(User, request.user)))

    @extend_schema(request=None, responses=ProofSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])  # droits vérifiés par le circuit
    def withdraw(self, request: Request, uuid: str) -> Response:
        """L'étudiant retire sa soumission avant examen : la preuve redevient un brouillon."""
        return self._answer(withdraw(self.get_object(), cast(User, request.user)))

    @extend_schema(request=ReviewSerializer, responses=ProofSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])  # droits vérifiés par le circuit
    def review(self, request: Request, uuid: str) -> Response:
        """Un enseignant d'une SAÉ des traces valide la preuve, ou la renvoie avec un motif."""
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return self._answer(review(self.get_object(), cast(User, request.user), data["decision"], data["comment"]))

    @extend_schema(request=RevokeSerializer, responses=ProofSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])  # droits vérifiés par le circuit
    def revoke(self, request: Request, uuid: str) -> Response:
        """Un enseignant qui pourrait la valider dévalide la preuve, avec un motif : elle est à retravailler."""
        serializer = RevokeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._answer(revoke(self.get_object(), cast(User, request.user), serializer.validated_data["comment"]))

    @extend_schema(responses=ProofHistoryEntrySerializer(many=True))
    @action(detail=True, methods=["get"], pagination_class=None)
    def history(self, request: Request, uuid: str) -> Response:
        """Toutes les étapes du circuit, avec la version soumise à chaque soumission."""
        events = self.get_object().events.select_related("actor")
        return Response(ProofHistoryEntrySerializer(events, many=True).data)


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("student", OpenApiTypes.UUID, description="Étudiant (uuid)"),
            OpenApiParameter("situation", OpenApiTypes.UUID, description="Situation"),
            OpenApiParameter("published", OpenApiTypes.BOOL, description="Publiées, ou brouillons"),
        ]
    ),
    create=extend_schema(request=AssessmentWriteSerializer, responses={201: AssessmentSerializer}),
    partial_update=extend_schema(request=AssessmentWriteSerializer, responses=AssessmentSerializer),
)
class AssessmentViewSet(ScopedModelViewSet):
    """Évaluations : brouillon modifiable par ses co-évaluateurs, puis publiée une fois pour toutes."""

    lookup_field = "uuid"
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        if self.action in ("create", "partial_update"):
            return AssessmentWriteSerializer
        return AssessmentSerializer

    def base_queryset(self) -> QuerySet[Any]:
        qs = Assessment.objects.select_related("student", "situation").prefetch_related(
            "assessors",
            "criteria",
            Prefetch(
                "outcome_lines",
                queryset=OutcomeAssessment.objects.select_related("outcome__level").prefetch_related("proofs"),
            ),
            Prefetch("axes", queryset=ImprovementAxis.objects.prefetch_related("outcomes")),
        )
        params = self.request.query_params
        for name, field in (("student", "student__uuid"), ("situation", "situation")):
            if value := params.get(name):
                try:
                    qs = qs.filter(**{field: uuid.UUID(value)})
                except ValueError:  # identifiant mal formé : aucun résultat
                    return qs.none()
        if (published := params.get("published")) in ("true", "false"):
            qs = qs.filter(published_at__isnull=published == "false")
        return qs

    @extend_schema(
        parameters=[OpenApiParameter("student", OpenApiTypes.UUID, description="Étudiant ; par défaut, soi-même")],
        responses=FilmSerializer,
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def film(self, request: Request) -> Response:
        """Film de la progression : les évaluations publiées que l'on peut lire, rejouées dans l'ordre."""
        student = request.query_params.get("student") or str(cast(User, request.user).uuid)
        try:
            student_id = uuid.UUID(student)
        except ValueError:
            raise NotFound from None
        assessments = (
            scope_queryset(request.user, Assessment.objects.filter(student__uuid=student_id))
            .filter(published_at__isnull=False)
            .select_related("situation", "grid_version__grid")
            .prefetch_related(
                "assessors",
                "criteria",
                Prefetch(
                    "outcome_lines",
                    queryset=OutcomeAssessment.objects.select_related("outcome__level__competence"),
                ),
            )
            .order_by("published_at", "pk")
        )
        return Response(FilmSerializer(build_film(assessments)).data)

    @extend_schema(
        parameters=[OpenApiParameter("situation", OpenApiTypes.UUID, required=True, description="Situation")],
        responses=RosterEntrySerializer(many=True),
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def roster(self, request: Request) -> Response:
        """Étudiants de la situation et leur dernière évaluation visible, pour qui l'évalue ou la dirige."""
        user = cast(User, request.user)
        try:
            situation_id = uuid.UUID(request.query_params.get("situation", ""))
        except ValueError:
            raise NotFound from None
        situation = scope_queryset(user, Situation.objects.select_related("department")).filter(pk=situation_id).first()
        if situation is None:
            raise NotFound
        competence_lead = RoleAssignment.objects.active().filter(
            user=user, role=Role.COMPETENCE_LEAD, department=situation.department_id
        )
        if not (
            user.has_perm("situations.change_situation", situation)
            or teaches_situation(user, situation)
            or is_director_of(user, situation)
            or competence_lead.exists()
        ):
            raise PermissionDenied(
                "Réservé à l'équipe de la situation, aux responsables de compétence et au directeur."
            )
        students = situation_students(situation).annotate(
            trace_count=_count(Trace.objects.filter(situation=situation, owner=OuterRef("pk"))),
            contextualized_count=_count(
                Trace.objects.filter(situation=situation, owner=OuterRef("pk"), context_status=Trace.ContextStatus.DONE)
            ),
            proof_count=_count(
                Proof.objects.filter(
                    Exists(ProofTrace.objects.filter(proof=OuterRef("pk"), trace__situation=situation)),
                    portfolio__student=OuterRef("pk"),
                )
            ),
            positioned_count=Subquery(
                Positioning.objects.filter(situation=situation, student=OuterRef("pk"))
                .order_by()
                .values("student")
                .annotate(n=Count("outcome", distinct=True))
                .values("n")[:1]
            ),
            last_deposit=Subquery(
                Trace.objects.filter(situation=situation, owner=OuterRef("pk"))
                .order_by("-created_at")
                .values("created_at")[:1]
            ),
        )
        groups: dict[int, list[str]] = {}
        if situation.semester_id:
            for student_id, name in Enrollment.objects.filter(
                semester=situation.semester_id, status=Enrollment.Status.ACTIVE, groups__isnull=False
            ).values_list("student_id", "groups__name"):
                groups.setdefault(student_id, []).append(name)
        latest: dict[int, Assessment] = {}
        for assessment in self.get_queryset().filter(situation=situation).order_by("created_at"):
            latest[assessment.student_id] = assessment
        rows = [
            {
                "student": student,
                "assessment": latest.get(student.pk),
                "groups": sorted(groups.get(student.pk, [])),
                "trace_count": student.trace_count,
                "contextualized_count": student.contextualized_count,
                "proof_count": student.proof_count,
                "positioned_count": student.positioned_count or 0,
                "last_deposit": student.last_deposit,
            }
            for student in students.order_by("last_name", "first_name")
        ]
        return Response(RosterEntrySerializer(rows, many=True).data)  # type: ignore[arg-type]

    @extend_schema(
        parameters=[OpenApiParameter("student", OpenApiTypes.UUID, required=True, description="Étudiant (uuid)")],
        responses=TraceOwnerSerializer(many=True),
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def assessors(self, request: Request) -> Response:
        """Co-évaluateurs possibles pour un étudiant : les personnels ayant un rôle dans son département."""
        user = cast(User, request.user)
        try:
            student = User.objects.filter(uuid=uuid.UUID(request.query_params.get("student", ""))).first()
        except ValueError:
            raise NotFound from None
        if student is None or not student.is_student:
            raise NotFound
        if not has_role_with(user, student):
            raise PermissionDenied("Réservé aux personnels du département de l'étudiant.")
        departments = Enrollment.objects.filter(student=student).values("semester__department")
        staff = (
            User.objects.filter(
                pk__in=RoleAssignment.objects.active().filter(department__in=departments).values("user"),
                student_number__isnull=True,
                is_active=True,
            )
            .order_by("last_name", "first_name")
            .distinct()
        )
        return Response(TraceOwnerSerializer(staff, many=True).data)

    @extend_schema(request=PublishSerializer, responses=AssessmentSerializer)
    @action(detail=True, methods=["post"])
    def publish(self, request: Request, uuid: str) -> Response:
        assessment = self.get_object()
        serializer = PublishSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        published = publish(assessment, cast(User, request.user), serializer.validated_data["confirm_regression"])
        fresh = self.get_queryset().get(pk=published.pk)
        return Response(AssessmentSerializer(fresh, context=self.get_serializer_context()).data)


@extend_schema_view(
    list=extend_schema(
        parameters=[OpenApiParameter("pending", OpenApiTypes.BOOL, description="En attente de décision, ou tranchées")]
    ),
)
class RegressionViewSet(ScopedViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    """Régressions publiées : le responsable de la compétence les tranche, le directeur les voit."""

    serializer_class = RegressionSerializer

    def base_queryset(self) -> QuerySet[Any]:
        qs = (
            OutcomeAssessment.objects.select_related(
                "assessment__student",
                "assessment__situation",
                "outcome__level__competence",
                "regression_decided_by",
            )
            .prefetch_related("assessment__assessors")
            .order_by("-assessment__published_at", "pk")
        )
        if (pending := self.request.query_params.get("pending")) in ("true", "false"):
            qs = (qs.filter if pending == "true" else qs.exclude)(regression_decision=RegressionDecision.PENDING)
        return qs

    @extend_schema(request=RegressionDecisionSerializer, responses=RegressionSerializer)
    @action(detail=True, methods=["post"])
    def decide(self, request: Request, pk: str) -> Response:
        line = self.get_object()
        serializer = RegressionDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        decide_regression(line, cast(User, request.user), data["decision"], data["note"])
        fresh = self.get_queryset().get(pk=line.pk)
        return Response(RegressionSerializer(fresh, context=self.get_serializer_context()).data)


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("student", OpenApiTypes.UUID, description="Étudiant (uuid)"),
            OpenApiParameter("situation", OpenApiTypes.UUID, description="Situation"),
            OpenApiParameter("outcome", OpenApiTypes.UUID, description="AC"),
        ]
    ),
)
class PositioningViewSet(ScopedViewSet, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin):
    """Positionnements de l'étudiant : ajout seul, le dernier fait foi."""

    lookup_field = "uuid"
    serializer_class = PositioningSerializer

    def base_queryset(self) -> QuerySet[Any]:
        qs = Positioning.objects.select_related("student", "outcome", "situation")
        params = self.request.query_params
        for name, field in (("student", "student__uuid"), ("situation", "situation"), ("outcome", "outcome")):
            if value := params.get(name):
                try:
                    qs = qs.filter(**{field: uuid.UUID(value)})
                except ValueError:  # identifiant mal formé : aucun résultat
                    return qs.none()
        return qs
