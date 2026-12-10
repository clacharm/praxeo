"""Ouverture des PAÉ : compétences et niveau ouverts pour l'inscription en cours."""

from __future__ import annotations

from typing import Any

from django.db.models import Q, QuerySet

from apps.core.models import User
from apps.organization.models import Enrollment
from apps.organization.scopes import current_enrollment
from apps.referentials.models import Competence, LearningOutcome

from .models import VALIDATED_LEVELS, ImprovementAxis, OutcomeAssessment, Portfolio, Positioning, RegressionDecision


def open_level(enrollment: Enrollment | None) -> int:
    """Niveau de l'année en cours : S1-S2 → 1, S3-S4 → 2, S5-S6 → 3 (0 sans inscription)."""
    return 0 if enrollment is None else (enrollment.semester.number + 1) // 2


def open_competences(enrollment: Enrollment | None) -> QuerySet[Competence]:
    """Compétences du référentiel du semestre (communes et du parcours) qui ont un niveau ouvert."""
    if enrollment is None:
        return Competence.objects.none()
    return (
        Competence.objects.filter(programme=enrollment.semester.programme)
        .filter(Q(track__isnull=True) | Q(track=enrollment.track_id))
        .filter(levels__number__lte=open_level(enrollment))
        .distinct()
    )


def open_outcomes(portfolio: Portfolio, level: int) -> QuerySet[LearningOutcome]:
    """AC de la compétence du PAÉ, jusqu'au niveau ouvert."""
    return (
        LearningOutcome.objects.filter(level__competence=portfolio.competence_id, level__number__lte=level)
        .select_related("level")
        .order_by("level__number", "order", "code")
    )


def student_level(student: User) -> int:
    return open_level(current_enrollment(student))


def ensure_portfolios(student: User) -> None:
    """Crée les PAÉ des compétences ouvertes qui n'existent pas encore (idempotent)."""
    for competence in open_competences(current_enrollment(student)):
        Portfolio.objects.get_or_create(student=student, competence=competence)


def outcome_progress(student_id: int, outcome_ids: list[Any]) -> dict[Any, dict[str, Any]]:
    """Pour chaque AC : dernier état publié, validations (lieu, date), dernier positionnement, axes en cours."""
    progress: dict[Any, dict[str, Any]] = {
        pk: {"current": None, "validations": [], "positioning": None, "axes": []} for pk in outcome_ids
    }
    lines = (
        OutcomeAssessment.objects.filter(
            assessment__student_id=student_id, assessment__published_at__isnull=False, outcome__in=outcome_ids
        )
        .exclude(regression_decision=RegressionDecision.OVERRULED)  # annulée : le niveau validé reste
        .select_related("assessment__situation")
        .order_by("assessment__published_at", "pk")
    )
    latest_assessment: dict[Any, Any] = {}
    for line in lines:
        entry = {
            "level": line.level,
            "date": line.assessment.published_at,
            "situation": line.assessment.situation.title if line.assessment.situation else None,
            "regression": line.regression,
            "regression_decision": line.regression_decision,
        }
        progress[line.outcome_id]["current"] = entry
        latest_assessment[line.outcome_id] = line.assessment_id
        if line.level in VALIDATED_LEVELS:
            progress[line.outcome_id]["validations"].append(entry)
    axes = ImprovementAxis.objects.filter(assessment__in=set(latest_assessment.values())).prefetch_related("outcomes")
    for axis in axes:
        for outcome in axis.outcomes.all():
            if latest_assessment.get(outcome.pk) == axis.assessment_id:
                progress[outcome.pk]["axes"].append(axis.text)
    positionings = (
        Positioning.objects.filter(student_id=student_id, outcome__in=outcome_ids)
        .select_related("situation")
        .order_by("created_at", "pk")
    )
    for positioning in positionings:
        progress[positioning.outcome_id]["positioning"] = {
            "value": positioning.value,
            "date": positioning.created_at,
            "situation": positioning.situation.title if positioning.situation else None,
        }
    return progress
