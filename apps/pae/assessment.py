"""Évaluation des AC : qui peut évaluer, sur quels AC, et les contrôles de publication."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role, ScopeType
from apps.core.models import Department, User
from apps.organization.models import Enrollment
from apps.organization.scopes import current_enrollment
from apps.referentials.models import LearningOutcome
from apps.situations.models import Situation
from apps.situations.rules import teaches_situation

from .models import DEFAULT_AXES_BY_LEVEL, VALIDATED_LEVELS, Assessment, OutcomeAssessment, RegressionDecision
from .services import open_competences, open_level


def student_departments(student: User) -> QuerySet[Any]:
    return Enrollment.objects.filter(student=student).values("semester__department")


def open_outcomes_for(student: User) -> QuerySet[LearningOutcome]:
    """AC ouverts pour l'étudiant : compétences ouvertes, niveaux jusqu'à celui de l'année."""
    enrollment = current_enrollment(student)
    return LearningOutcome.objects.filter(
        level__competence__in=open_competences(enrollment), level__number__lte=open_level(enrollment)
    )


def led_competences(user: User, student: User) -> QuerySet[Any]:
    """Compétences dont l'utilisateur est responsable, dans un département de l'étudiant."""
    return (
        RoleAssignment.objects.active()
        .filter(
            user=user,
            role=Role.COMPETENCE_LEAD,
            scope_type=ScopeType.COMPETENCE,
            department__in=student_departments(student),
        )
        .values("scope_id")
    )


def leads(user: User, situation: Situation | None) -> bool:
    """Architecte ou enseignant de la situation."""
    return situation is not None and bool(teaches_situation(user, situation))


def can_assess(user: User, student: User, situation: Situation | None) -> bool:
    """Équipe de la situation (architecte, enseignants), ou responsable d'une compétence dans le département de l'étudiant."""
    return leads(user, situation) or led_competences(user, student).exists()


def allowed_outcomes(user: User, student: User, situation: Situation | None) -> set[Any]:
    """AC que l'utilisateur peut évaluer : ouverts pour l'étudiant, et visés par sa situation ou de sa compétence."""
    opened = open_outcomes_for(student)
    allowed = set(opened.filter(level__competence__in=led_competences(user, student)).values_list("pk", flat=True))
    if situation is not None and leads(user, situation):
        allowed |= set(opened.filter(situations=situation).values_list("pk", flat=True))
    return allowed


def has_role_with(user: User, student: User) -> bool:
    """Peut être co-évaluateur : un rôle actif dans un département de l'étudiant."""
    return bool(RoleAssignment.objects.active().filter(user=user, department__in=student_departments(student)).exists())


def assessment_department(assessment: Assessment) -> Department | None:
    if assessment.situation_id:
        return assessment.situation.department  # type: ignore[union-attr]
    enrollment = current_enrollment(assessment.student)
    return enrollment.semester.department if enrollment else None


def axes_rule(department: Department | None) -> dict[str, tuple[int, int]]:
    """Nombre d'axes (min, max) par niveau ; ``settings["axes_by_level"]`` du département peut le remplacer."""
    rule = dict(DEFAULT_AXES_BY_LEVEL)
    custom = (department.settings or {}).get("axes_by_level", {}) if department else {}
    for level, bounds in custom.items():
        if level in rule and isinstance(bounds, list | tuple) and len(bounds) == 2:
            rule[level] = (int(bounds[0]), int(bounds[1]))
    return rule


def current_lines(student: User, outcome_ids: Iterable[Any]) -> dict[Any, OutcomeAssessment]:
    """Dernière évaluation publiée de chaque AC (le dernier état publié fait foi, sauf régression annulée)."""
    lines = (
        OutcomeAssessment.objects.filter(
            assessment__student=student, assessment__published_at__isnull=False, outcome__in=list(outcome_ids)
        )
        .exclude(regression_decision=RegressionDecision.OVERRULED)
        .select_related("assessment__situation")
        .order_by("assessment__published_at", "pk")
    )
    return {line.outcome_id: line for line in lines}


def publish(assessment: Assessment, user: User, confirm_regression: bool) -> Assessment:
    """Publie l'évaluation, une seule fois, après tous les contrôles. Tout ou rien."""
    with transaction.atomic():
        assessment = (
            Assessment.objects.select_for_update(of=("self",))
            .select_related("situation__department", "student")
            .get(pk=assessment.pk)
        )
        if assessment.is_published:  # course entre deux publications : la seconde voit l'état verrouillé
            raise ValidationError({"detail": "Cette évaluation est déjà publiée."})
        if not assessment.assessors.filter(pk=user.pk).exists() or not can_assess(
            user, assessment.student, assessment.situation
        ):
            raise PermissionDenied("Seul un responsable de la situation ou de la compétence publie l'évaluation.")
        lines = list(assessment.outcome_lines.select_related("outcome"))
        if not lines and not assessment.criteria.exists():
            raise ValidationError({"detail": "Évaluez au moins un AC ou un critère avant de publier."})
        allowed = allowed_outcomes(user, assessment.student, assessment.situation)
        if refused := [line.outcome.code for line in lines if line.outcome_id not in allowed]:
            raise PermissionDenied(f"Vous ne pouvez pas publier l'évaluation de : {', '.join(refused)}.")

        errors: list[str] = []
        rule = axes_rule(assessment_department(assessment))
        axes_count: dict[Any, int] = {}
        for axis in assessment.axes.prefetch_related("outcomes"):
            for outcome in axis.outcomes.all():
                axes_count[outcome.pk] = axes_count.get(outcome.pk, 0) + 1
        for line in lines:
            low, high = rule[line.level]
            count = axes_count.get(line.outcome_id, 0)
            if not low <= count <= high:
                expected = str(low) if low == high else f"{low} à {high}"
                errors.append(
                    f"{line.outcome.code} ({line.get_level_display().lower()}) : {expected} axe(s) attendu(s), {count} saisi(s)."
                )
            if line.level == "exceeded" and not line.comment.strip():
                errors.append(f"{line.outcome.code} : « dépassé » demande un commentaire.")
        if errors:
            raise ValidationError({"detail": errors})

        previous = current_lines(assessment.student, [line.outcome_id for line in lines])
        regressions = [
            line
            for line in lines
            if line.outcome_id in previous
            and previous[line.outcome_id].level in VALIDATED_LEVELS
            and line.level not in VALIDATED_LEVELS
        ]
        if regressions and not confirm_regression:
            raise ValidationError(
                {
                    "code": "regression",
                    "outcomes": [line.outcome.code for line in regressions],
                    "detail": "Ces AC étaient validés : confirmez la régression, avec un commentaire sur chacun.",
                }
            )
        if missing := [line.outcome.code for line in regressions if not line.comment.strip()]:
            raise ValidationError({"detail": [f"{code} : une régression demande un commentaire." for code in missing]})
        for line in regressions:  # signalée au responsable de la compétence, qui tranche
            line.regression = True
            line.regression_from = previous[line.outcome_id].level
            line.regression_decision = RegressionDecision.PENDING
            line.save(update_fields=["regression", "regression_from", "regression_decision"])

        assessment.published_at = timezone.now()
        assessment.published_by = user
        assessment.save(update_fields=["published_at", "published_by", "updated_at"])
    return assessment


def decide_regression(line: OutcomeAssessment, user: User, decision: str, note: str) -> OutcomeAssessment:
    """Le responsable de la compétence maintient la régression, ou l'annule (le niveau validé est rétabli). Une fois."""
    with transaction.atomic():
        line = OutcomeAssessment.objects.select_for_update().get(pk=line.pk)
        if line.regression_decision != RegressionDecision.PENDING:
            raise ValidationError({"detail": "Cette régression a déjà été tranchée."})
        if decision == RegressionDecision.OVERRULED and not note.strip():
            raise ValidationError({"note": ["Expliquez pourquoi la régression est annulée."]})
        line.regression_decision = decision
        line.regression_note = note
        line.regression_decided_by = user
        line.regression_decided_at = timezone.now()
        line.save(
            update_fields=["regression_decision", "regression_note", "regression_decided_by", "regression_decided_at"]
        )
    return line
