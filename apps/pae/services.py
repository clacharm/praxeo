"""Ouverture des PAÉ : compétences et niveau ouverts pour l'inscription en cours."""

from __future__ import annotations

from django.db.models import Q, QuerySet

from apps.core.models import User
from apps.organization.models import Enrollment
from apps.organization.scopes import current_enrollment
from apps.referentials.models import Competence, LearningOutcome

from .models import Portfolio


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
