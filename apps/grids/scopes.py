"""Les grilles se lisent dans les départements où l'on enseigne."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from apps.core.models import User

from .access import author_departments


def scope_grids(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    return qs.filter(department__in=author_departments(user))


def scope_versions(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    return qs.filter(grid__department__in=author_departments(user))
