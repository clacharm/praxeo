"""Évaluations (brouillon puis publiées) et positionnements."""

from __future__ import annotations

from typing import Any, cast

from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.authz.scoping import scope_queryset
from apps.core.models import User
from apps.referentials.models import LearningOutcome
from apps.situations.models import Situation
from apps.traces.scopes import can_deposit
from apps.traces.serializers import SituationRefSerializer, TraceOwnerSerializer

from .assessment import allowed_outcomes, can_assess, has_role_with, open_outcomes_for
from .models import (
    REGRESSION_VERDICTS,
    Assessment,
    CriterionAssessment,
    ImprovementAxis,
    Level,
    OutcomeAssessment,
    Positioning,
    Proof,
    RegressionDecision,
)
from .serializers import OutcomeRefSerializer

# --- Lecture ----------------------------------------------------------------------------


class OutcomeLineSerializer(serializers.ModelSerializer[OutcomeAssessment]):
    outcome = OutcomeRefSerializer(read_only=True)
    proofs = serializers.SlugRelatedField[Proof](slug_field="uuid", many=True, read_only=True)
    # Vide hors régression : le schéma doit le dire.
    regression_decision = serializers.ChoiceField(choices=RegressionDecision.choices, allow_blank=True, read_only=True)

    class Meta:
        model = OutcomeAssessment
        fields = ["outcome", "level", "comment", "proofs", "regression", "regression_decision", "regression_note"]
        read_only_fields = fields


class CriterionLineSerializer(serializers.ModelSerializer[CriterionAssessment]):
    class Meta:
        model = CriterionAssessment
        fields = ["criterion", "level", "comment"]


class AxisSerializer(serializers.ModelSerializer[ImprovementAxis]):
    outcomes = serializers.SlugRelatedField[LearningOutcome](slug_field="code", many=True, read_only=True)

    class Meta:
        model = ImprovementAxis
        fields = ["id", "text", "outcomes"]
        read_only_fields = fields


class AssessmentSerializer(serializers.ModelSerializer[Assessment]):
    """Évaluation telle qu'on la lit."""

    student = TraceOwnerSerializer(read_only=True)
    situation = SituationRefSerializer(read_only=True, allow_null=True)
    assessors = TraceOwnerSerializer(many=True, read_only=True)
    outcomes = OutcomeLineSerializer(source="outcome_lines", many=True, read_only=True)
    criteria = CriterionLineSerializer(many=True, read_only=True)
    axes = AxisSerializer(many=True, read_only=True)
    can_edit = serializers.SerializerMethodField()
    can_publish = serializers.SerializerMethodField()

    class Meta:
        model = Assessment
        fields = [
            "uuid",
            "student",
            "situation",
            "assessors",
            "comment",
            "outcomes",
            "criteria",
            "axes",
            "published_at",
            "created_at",
            "updated_at",
            "can_edit",
            "can_publish",
        ]
        read_only_fields = fields

    def _user(self) -> Any:
        request = self.context.get("request")
        return request.user if request else None

    def get_can_edit(self, obj: Assessment) -> bool:
        user = self._user()
        return bool(user and user.has_perm("pae.change_assessment", obj))

    def get_can_publish(self, obj: Assessment) -> bool:
        user = self._user()
        return bool(self.get_can_edit(obj) and can_assess(user, obj.student, obj.situation))


# --- Écriture ---------------------------------------------------------------------------


class OutcomeLineWriteSerializer(serializers.Serializer[dict[str, Any]]):
    outcome = serializers.SlugRelatedField[LearningOutcome](
        slug_field="uuid", queryset=LearningOutcome.objects.select_related("level")
    )
    level = serializers.ChoiceField(choices=Level.choices)
    comment = serializers.CharField(max_length=5000, allow_blank=True, required=False, default="")
    proofs = serializers.SlugRelatedField[Proof](
        slug_field="uuid", many=True, required=False, queryset=Proof.objects.select_related("portfolio")
    )


class CriterionLineWriteSerializer(serializers.Serializer[dict[str, Any]]):
    criterion = serializers.ChoiceField(choices=CriterionAssessment.Criterion.choices)
    level = serializers.ChoiceField(choices=Level.choices)
    comment = serializers.CharField(max_length=5000, allow_blank=True, required=False, default="")


class AxisWriteSerializer(serializers.Serializer[dict[str, Any]]):
    text = serializers.CharField(max_length=2000)
    outcomes = serializers.SlugRelatedField[LearningOutcome](
        slug_field="uuid", many=True, queryset=LearningOutcome.objects.all()
    )


class _VisibleSituation(serializers.SlugRelatedField[Situation]):
    def get_queryset(self) -> Any:
        return scope_queryset(self.context["request"].user, Situation.objects.select_related("department"))


class AssessmentWriteSerializer(serializers.ModelSerializer[Assessment]):
    """Création et modification d'un brouillon. Les listes fournies remplacent les anciennes."""

    student = serializers.SlugRelatedField[User](
        slug_field="uuid", queryset=User.objects.filter(student_number__isnull=False, is_active=True)
    )
    situation = _VisibleSituation(slug_field="uuid", required=False, allow_null=True)
    assessors = serializers.SlugRelatedField[User](
        slug_field="uuid", many=True, required=False, queryset=User.objects.filter(is_active=True)
    )
    outcomes = OutcomeLineWriteSerializer(many=True, required=False)
    criteria = CriterionLineWriteSerializer(many=True, required=False)
    axes = AxisWriteSerializer(many=True, required=False)

    class Meta:
        model = Assessment
        fields = ["student", "situation", "assessors", "comment", "outcomes", "criteria", "axes"]

    def get_fields(self) -> dict[str, Any]:
        fields = super().get_fields()
        if self.instance is not None:  # l'étudiant et la situation d'une évaluation ne changent pas
            fields["student"].read_only = True
            fields["situation"].read_only = True
        return fields

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = cast(User, self.context["request"].user)
        instance: Assessment | None = self.instance
        student = attrs.get("student") or cast(Assessment, instance).student
        situation = attrs.get("situation") if instance is None else instance.situation
        if instance is None:
            if situation is not None and not can_deposit(student, situation):
                raise serializers.ValidationError({"situation": "Cet étudiant ne participe pas à cette situation."})
            if not can_assess(user, student, situation):
                raise PermissionDenied("Seul un responsable de la situation ou de la compétence évalue.")

        assessors = attrs.get("assessors")
        if assessors is not None:
            if instance is None and user not in assessors:
                assessors = [user, *assessors]
            if any(not has_role_with(a, student) for a in assessors):
                raise serializers.ValidationError(
                    {"assessors": "Chaque évaluateur doit avoir un rôle dans le département."}
                )
            attrs["assessors"] = list(dict.fromkeys(assessors))
        current_assessors = attrs.get("assessors") or (list(instance.assessors.all()) if instance else [user])

        allowed: set[Any] = set()
        for assessor in current_assessors:
            allowed |= allowed_outcomes(assessor, student, situation)
        lines = attrs.get("outcomes")
        line_ids = (
            {line["outcome"].pk for line in lines}
            if lines is not None
            else set(instance.outcome_lines.values_list("outcome_id", flat=True) if instance else [])
        )
        if lines is not None:
            if len(line_ids) != len(lines):
                raise serializers.ValidationError({"outcomes": "Chaque AC n'apparaît qu'une fois."})
            if any(line["outcome"].pk not in allowed for line in lines):
                raise serializers.ValidationError(
                    {"outcomes": "Un AC ne peut pas être évalué ici par ces évaluateurs."}
                )
            for line in lines:
                if any(p.portfolio.student_id != student.pk for p in line.get("proofs", [])):
                    raise serializers.ValidationError({"outcomes": "Les preuves doivent être celles de l'étudiant."})
        criteria = attrs.get("criteria")
        if criteria is not None and len({c["criterion"] for c in criteria}) != len(criteria):
            raise serializers.ValidationError({"criteria": "Chaque critère n'apparaît qu'une fois."})
        axes = attrs.get("axes")
        if axes is not None and any(
            not a["outcomes"] or any(o.pk not in line_ids for o in a["outcomes"]) for a in axes
        ):
            raise serializers.ValidationError({"axes": "Chaque axe porte sur un ou plusieurs AC évalués ici."})
        return attrs

    def _write_children(self, assessment: Assessment, data: dict[str, Any]) -> None:
        if (lines := data.get("outcomes")) is not None:
            assessment.outcome_lines.all().delete()
            for line in lines:
                line_row = OutcomeAssessment.objects.create(
                    assessment=assessment, outcome=line["outcome"], level=line["level"], comment=line["comment"].strip()
                )
                line_row.proofs.set(line.get("proofs", []))
            if data.get("axes") is None:  # un axe ne garde que les AC encore évalués ; vide, il disparaît
                kept = {line["outcome"].pk for line in lines}
                for axis in assessment.axes.prefetch_related("outcomes"):
                    axis.outcomes.set([o for o in axis.outcomes.all() if o.pk in kept])
                assessment.axes.filter(outcomes__isnull=True).delete()
        if (criteria := data.get("criteria")) is not None:
            assessment.criteria.all().delete()
            CriterionAssessment.objects.bulk_create(
                CriterionAssessment(
                    assessment=assessment, comment=c["comment"].strip(), **{k: c[k] for k in ("criterion", "level")}
                )
                for c in criteria
            )
        if (axes := data.get("axes")) is not None:
            assessment.axes.all().delete()
            for order, axis in enumerate(axes):
                axis_row = ImprovementAxis.objects.create(assessment=assessment, text=axis["text"].strip(), order=order)
                axis_row.outcomes.set(axis["outcomes"])

    def create(self, validated_data: dict[str, Any]) -> Assessment:
        user = cast(User, self.context["request"].user)
        children = {k: validated_data.pop(k, None) for k in ("outcomes", "criteria", "axes")}
        assessors = validated_data.pop("assessors", None) or [user]
        with transaction.atomic():
            assessment = Assessment.objects.create(created_by=user, **validated_data)
            assessment.assessors.set(assessors)
            self._write_children(assessment, children)
        return assessment

    def update(self, instance: Assessment, validated_data: dict[str, Any]) -> Assessment:
        children = {k: validated_data.pop(k, None) for k in ("outcomes", "criteria", "axes")}
        assessors = validated_data.pop("assessors", None)
        with transaction.atomic():
            instance = super().update(instance, validated_data)
            if assessors is not None:
                instance.assessors.set(assessors)
            self._write_children(instance, children)
        return instance

    def to_representation(self, instance: Assessment) -> dict[str, Any]:
        return AssessmentSerializer(instance, context=self.context).data


class AssessmentStateSerializer(serializers.ModelSerializer[Assessment]):
    class Meta:
        model = Assessment
        fields = ["uuid", "published_at"]
        read_only_fields = fields


class RosterEntrySerializer(serializers.Serializer[dict[str, Any]]):
    student = TraceOwnerSerializer(read_only=True)
    assessment = AssessmentStateSerializer(read_only=True, allow_null=True)
    groups = serializers.ListField(child=serializers.CharField(), read_only=True)
    trace_count = serializers.IntegerField(read_only=True)
    contextualized_count = serializers.IntegerField(read_only=True)
    proof_count = serializers.IntegerField(read_only=True)
    positioned_count = serializers.IntegerField(
        read_only=True, help_text="AC sur lesquels l'étudiant s'est positionné ici"
    )
    last_deposit = serializers.DateTimeField(read_only=True, allow_null=True)


class PublishSerializer(serializers.Serializer[dict[str, Any]]):
    confirm_regression = serializers.BooleanField(required=False, default=False)


# --- Positionnement ---------------------------------------------------------------------


class PositioningSerializer(serializers.ModelSerializer[Positioning]):
    outcome = serializers.SlugRelatedField[LearningOutcome](slug_field="uuid", queryset=LearningOutcome.objects.all())
    situation = _VisibleSituation(slug_field="uuid", required=False, allow_null=True)
    student = serializers.UUIDField(source="student.uuid", read_only=True)

    class Meta:
        model = Positioning
        fields = ["uuid", "student", "outcome", "situation", "value", "created_at"]
        read_only_fields = ["uuid", "student", "created_at"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = cast(User, self.context["request"].user)
        if not open_outcomes_for(user).filter(pk=attrs["outcome"].pk).exists():
            raise serializers.ValidationError({"outcome": "Cet AC n'est pas ouvert pour vous."})
        situation = attrs.get("situation")
        if situation is not None and not (
            can_deposit(user, situation) and situation.targeted_outcomes.filter(pk=attrs["outcome"].pk).exists()
        ):
            raise serializers.ValidationError(
                {"situation": "Positionnez-vous sur un AC visé par une de vos situations."}
            )
        return attrs

    def create(self, validated_data: dict[str, Any]) -> Positioning:
        return Positioning.objects.create(student=self.context["request"].user, **validated_data)


# --- Régressions --------------------------------------------------------------------------


class RegressionSerializer(serializers.ModelSerializer[OutcomeAssessment]):
    """Une régression publiée, telle que la voit le responsable de la compétence."""

    student = TraceOwnerSerializer(source="assessment.student", read_only=True)
    situation = SituationRefSerializer(source="assessment.situation", read_only=True, allow_null=True)
    assessors = TraceOwnerSerializer(source="assessment.assessors", many=True, read_only=True)
    published_at = serializers.DateTimeField(source="assessment.published_at", read_only=True)
    outcome = OutcomeRefSerializer(read_only=True)
    competence = serializers.CharField(source="outcome.level.competence.short_name", read_only=True)
    decided_by = TraceOwnerSerializer(source="regression_decided_by", read_only=True, allow_null=True)
    can_decide = serializers.SerializerMethodField()

    class Meta:
        model = OutcomeAssessment
        fields = [
            "id",
            "student",
            "situation",
            "assessors",
            "published_at",
            "outcome",
            "competence",
            "level",
            "regression_from",
            "comment",
            "regression_decision",
            "regression_note",
            "decided_by",
            "regression_decided_at",
            "can_decide",
        ]
        read_only_fields = fields

    def get_can_decide(self, obj: OutcomeAssessment) -> bool:
        return bool(self.context["request"].user.has_perm("pae.change_outcomeassessment", obj))


class RegressionDecisionSerializer(serializers.Serializer[dict[str, Any]]):
    decision = serializers.ChoiceField(choices=REGRESSION_VERDICTS)
    note = serializers.CharField(max_length=5000, required=False, allow_blank=True, default="")
