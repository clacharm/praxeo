"""Qui fait quoi avec les grilles (décision du 2026-12-12) :

- tout enseignant du département (rôle d'enseignement en vigueur) lit les grilles et en crée ;
- chacun modifie ses propres grilles ; le directeur et l'administrateur, toutes celles du département ;
- on dérive une grille pour une SAÉ dont on est l'équipe (responsable ou enseignant) ; le directeur, pour toutes.
"""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import SITUATION_STAFF, Role, ScopeType
from apps.core.models import Department, User
from apps.situations.models import Situation

GRID_AUTHORS: tuple[str, ...] = (
    Role.ADMIN,
    Role.DIRECTOR,
    Role.SITUATION_LEAD,
    Role.SITUATION_TEACHER,
    Role.COMPETENCE_LEAD,
    Role.PAE_REFERENT,
    Role.PPP_TEACHER,
)
GRID_MANAGERS: tuple[str, ...] = (Role.ADMIN, Role.DIRECTOR)


def _roles(user: User) -> QuerySet[Any]:
    return RoleAssignment.objects.active().filter(user_id=user.pk)


def author_departments(user: User) -> QuerySet[Any]:
    """Départements où l'utilisateur lit et crée des grilles."""
    return _roles(user).filter(role__in=GRID_AUTHORS).values("department")


def is_author_in(user: User, department: Department) -> bool:
    return bool(_roles(user).filter(role__in=GRID_AUTHORS, department=department).exists())


def manages(user: User, department: Department) -> bool:
    return bool(_roles(user).filter(role__in=GRID_MANAGERS, department=department).exists())


def in_team(user: User, situation: Situation) -> bool:
    """Responsable ou enseignant de la SAÉ, ou directeur et administrateur de son département."""
    if manages(user, situation.department):
        return True
    return bool(
        _roles(user)
        .filter(
            role__in=SITUATION_STAFF,
            scope_type=ScopeType.SITUATION,
            scope_id=situation.pk,
            department=situation.department,
        )
        .exists()
    )
