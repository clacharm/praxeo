"""Évaluations (brouillon puis publiées) et positionnements."""

from __future__ import annotations

from typing import Any, cast

from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.authz.scoping import scope_queryset
from apps.core.models import User
from apps.grids.content import BLOCKS, MODES, GridScaleSerializer
from apps.grids.models import GridVersion
from apps.grids.services import version_in_effect
from apps.referentials.models import LearningOutcome
from apps.situations.models import Situation
from apps.traces.scopes import can_deposit
from apps.traces.serializers import SituationRefSerializer, TraceOwnerSerializer

from .assessment import allowed_outcomes, can_assess, has_role_with, open_outcomes_for
from .grading import RatingError, criteria_of, department_for, observables_of, rate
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


class ObservationSerializer(serializers.Serializer[dict[str, Any]]):
    """Un observable de l'AC, noté selon son mode dans la grille : un seul des trois champs est rempli."""

    key = serializers.CharField(max_length=40)
    level = serializers.ChoiceField(choices=Level.choices, allow_blank=True, required=False, default="")
    observed = serializers.BooleanField(allow_null=True, required=False, default=None)
    value = serializers.IntegerField(allow_null=True, required=False, default=None)


class GridVersionRefSerializer(serializers.ModelSerializer[GridVersion]):
    grid = serializers.UUIDField(source="grid_id", read_only=True)
    title = serializers.CharField(source="grid.title", read_only=True)

    class Meta:
        model = GridVersion
        fields = ["uuid", "grid", "title", "number"]
        read_only_fields = fields


class OutcomeLineSerializer(serializers.ModelSerializer[OutcomeAssessment]):
    outcome = OutcomeRefSerializer(read_only=True)
    observations = ObservationSerializer(many=True, read_only=True)
    proofs = serializers.SlugRelatedField[Proof](slug_field="uuid", many=True, read_only=True)
    # Vide hors régression : le schéma doit le dire.
    regression_decision = serializers.ChoiceField(choices=RegressionDecision.choices, allow_blank=True, read_only=True)

    class Meta:
        model = OutcomeAssessment
        fields = [
            "outcome",
            "level",
            "comment",
            "proofs",
            "observations",
            "regression",
            "regression_decision",
            "regression_note",
        ]
        read_only_fields = fields


class CriterionLineSerializer(serializers.ModelSerializer[CriterionAssessment]):
    level = serializers.ChoiceField(choices=Level.choices, allow_blank=True, read_only=True)

    class Meta:
        model = CriterionAssessment
        fields = ["criterion", "level", "observed", "value", "comment"]
        read_only_fields = fields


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
    grid_version = GridVersionRefSerializer(read_only=True, allow_null=True)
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
            "grid_version",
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
    observations = ObservationSerializer(many=True, required=False, default=list)


class CriterionLineWriteSerializer(serializers.Serializer[dict[str, Any]]):
    """Un critère de la grille, noté selon son mode : niveau, observé ou non, ou valeur sur le curseur."""

    criterion = serializers.CharField(max_length=40)
    level = serializers.ChoiceField(choices=Level.choices, allow_blank=True, required=False, default="")
    observed = serializers.BooleanField(allow_null=True, required=False, default=None)
    value = serializers.IntegerField(allow_null=True, required=False, default=None)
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
    grid_version = serializers.SlugRelatedField[GridVersion](
        slug_field="uuid",
        queryset=GridVersion.objects.filter(published_at__isnull=False).select_related("grid"),
        required=False,
        help_text="Version publiée de la grille ; par défaut, la grille en vigueur de la SAÉ. Ne change plus ensuite.",
    )
    assessors = serializers.SlugRelatedField[User](
        slug_field="uuid", many=True, required=False, queryset=User.objects.filter(is_active=True)
    )
    outcomes = OutcomeLineWriteSerializer(many=True, required=False)
    criteria = CriterionLineWriteSerializer(many=True, required=False)
    axes = AxisWriteSerializer(many=True, required=False)

    class Meta:
        model = Assessment
        fields = ["student", "situation", "grid_version", "assessors", "comment", "outcomes", "criteria", "axes"]

    def get_fields(self) -> dict[str, Any]:
        fields = super().get_fields()
        if self.instance is not None:  # l'étudiant, la situation et la grille d'une évaluation ne changent pas
            for name in ("student", "situation", "grid_version"):
                fields[name].read_only = True
        return fields

    def _grid_version(self, attrs: dict[str, Any], student: User, situation: Situation | None) -> GridVersion | None:
        instance: Assessment | None = self.instance
        if instance is not None and instance.grid_version is not None:
            return instance.grid_version
        department = department_for(student, situation)
        chosen: GridVersion | None = attrs.get("grid_version")
        if chosen is not None:
            visible = scope_queryset(self.context["request"].user, GridVersion.objects.filter(pk=chosen.pk))
            if not visible.exists() or chosen.grid.department_id != getattr(department, "pk", None):
                raise serializers.ValidationError({"grid_version": "Cette grille ne vaut pas pour cette évaluation."})
            return chosen
        version = version_in_effect(department, situation) if department is not None else None
        attrs["grid_version"] = version  # une évaluation ancienne sans grille reçoit la grille en vigueur
        return version

    def _check_ratings(self, attrs: dict[str, Any], version: GridVersion | None) -> None:
        """Les critères et les observables notés sont ceux de la grille, notés selon leur mode."""
        if version is None:
            return
        errors: dict[str, str] = {}
        known = criteria_of(version)
        try:
            for line in attrs.get("criteria") or []:
                if line["criterion"] not in known:
                    raise RatingError(f"Le critère « {line['criterion']} » n'est pas dans la grille.")
                line.update(rate(known[line["criterion"]], line))
        except RatingError as error:
            errors["criteria"] = str(error)
        try:
            for line in attrs.get("outcomes") or []:
                observables = observables_of(version, line["outcome"].code)
                line.setdefault("observations", [])  # une modification partielle ne remplit pas les valeurs par défaut
                keys = [o["key"] for o in line["observations"]]
                if len(set(keys)) != len(keys):
                    raise RatingError(f"{line['outcome'].code} : chaque observable n'apparaît qu'une fois.")
                rated = []
                for observation in line["observations"]:
                    if observation["key"] not in observables:
                        raise RatingError(f"{line['outcome'].code} : « {observation['key']} » n'est pas un observable.")
                    rated.append({"key": observation["key"], **rate(observables[observation["key"]], observation)})
                line["observations"] = rated
        except RatingError as error:
            errors["outcomes"] = str(error)
        if errors:
            raise serializers.ValidationError(errors)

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
        self._check_ratings(attrs, self._grid_version(attrs, student, situation))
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
                    assessment=assessment,
                    outcome=line["outcome"],
                    level=line["level"],
                    comment=line.get("comment", "").strip(),
                    observations=line.get("observations", []),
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
                    assessment=assessment,
                    comment=c.get("comment", "").strip(),
                    **{k: c[k] for k in ("criterion", "level", "observed", "value")},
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


# --- Film de la progression -----------------------------------------------------------------


class FilmOutcomeSerializer(serializers.ModelSerializer[LearningOutcome]):
    competence = serializers.CharField(source="level.competence.short_name", read_only=True)
    competence_number = serializers.IntegerField(source="level.competence.number", read_only=True)
    competence_level = serializers.IntegerField(source="level.number", read_only=True)

    class Meta:
        model = LearningOutcome
        fields = ["uuid", "code", "text", "competence", "competence_number", "competence_level"]
        read_only_fields = fields


class FilmRatingSerializer(serializers.Serializer[dict[str, Any]]):
    """Un critère ou un observable, noté, avec son libellé et son mode dans la version de grille utilisée."""

    key = serializers.CharField()
    label = serializers.CharField()  # type: ignore[assignment]  # clé « label » du JSON, pas Field.label
    mode = serializers.ChoiceField(choices=MODES)
    block = serializers.ChoiceField(choices=BLOCKS, allow_blank=True)
    scale = GridScaleSerializer(allow_null=True)
    level = serializers.ChoiceField(choices=Level.choices, allow_blank=True)
    observed = serializers.BooleanField(allow_null=True)
    value = serializers.IntegerField(allow_null=True)


class FilmChangeSerializer(serializers.Serializer[dict[str, Any]]):
    outcome = serializers.CharField(help_text="Code de l'AC")
    previous = serializers.ChoiceField(choices=Level.choices, allow_blank=True, help_text="Niveau avant cette image")
    level = serializers.ChoiceField(choices=Level.choices)
    counted = serializers.BooleanField(help_text="Faux pour une régression annulée : le niveau d'avant reste.")
    regression = serializers.BooleanField()
    regression_decision = serializers.ChoiceField(choices=RegressionDecision.choices, allow_blank=True)
    comment = serializers.CharField(allow_blank=True)
    observations = FilmRatingSerializer(many=True)


class FilmStateSerializer(serializers.Serializer[dict[str, Any]]):
    outcome = serializers.CharField()
    level = serializers.ChoiceField(choices=Level.choices)


class FilmFrameSerializer(serializers.Serializer[dict[str, Any]]):
    assessment = serializers.UUIDField()
    date = serializers.DateTimeField()
    situation = SituationRefSerializer(allow_null=True)
    assessors = TraceOwnerSerializer(many=True)
    grid_version = GridVersionRefSerializer(allow_null=True)
    grid_changed = serializers.BooleanField(help_text="La grille diffère de celle de l'image précédente.")
    changes = FilmChangeSerializer(many=True)
    criteria = FilmRatingSerializer(many=True)
    state = FilmStateSerializer(many=True, help_text="Niveau de chaque AC après cette image.")
    comment = serializers.CharField(allow_blank=True)


class FilmSerializer(serializers.Serializer[dict[str, Any]]):
    outcomes = FilmOutcomeSerializer(many=True)
    frames = FilmFrameSerializer(many=True)
