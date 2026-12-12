"""Les grilles se lisent dans les départements où l'on enseigne.

L'étudiant lit les versions publiées qui le concernent : la grille en vigueur de ses SAÉ (grille dérivée pour la SAÉ,
grille par défaut de son département) et la version de chacune de ses évaluations publiées.
"""

from __future__ import annotations

from typing import Any

from django.db.models import Q, QuerySet

from apps.core.models import User
from apps.organization.models import Enrollment
from apps.situations.models import Situation
from apps.situations.scopes import reaching

from .access import author_departments


def scope_grids(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    return qs.filter(department__in=author_departments(user))


def _student_versions(user: User) -> Q:
    departments = Enrollment.objects.filter(student=user, status=Enrollment.Status.ACTIVE).values(
        "semester__department"
    )
    return Q(published_at__isnull=False) & (
        Q(grid__situation__in=Situation.objects.filter(reaching(user)).values("pk"))
        | Q(grid__is_default=True, grid__department__in=departments)
        | Q(assessments__student=user, assessments__published_at__isnull=False)
    )


def scope_versions(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    if user.is_student:
        return qs.filter(_student_versions(user)).distinct()
    return qs.filter(grid__department__in=author_departments(user))
