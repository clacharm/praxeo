"""Prédicats django-rules communs. Les applications métier les combinent dans leurs propres règles."""

from __future__ import annotations

from typing import Any

import rules

from apps.core.models import Department, User

from .models import RoleAssignment
from .roles import Role


def department_of(obj: Any) -> Department | None:
    """Département d'un objet : lui-même, ou son attribut ``department``."""
    if isinstance(obj, Department):
        return obj
    return getattr(obj, "department", None)


def active_roles(user: User) -> Any:
    return RoleAssignment.objects.active().filter(user=user)


@rules.predicate
def is_director_of(user: User, obj: Any) -> bool:
    """Directeur des études du département de l'objet."""
    department = department_of(obj)
    if department is None or not user.is_authenticated:
        return False
    return bool(active_roles(user).filter(role=Role.DIRECTOR, department=department).exists())


@rules.predicate
def has_role_in_department(user: User, obj: Any) -> bool:
    """Un rôle quelconque, en vigueur, dans le département de l'objet."""
    department = department_of(obj)
    if department is None or not user.is_authenticated:
        return False
    return bool(active_roles(user).filter(department=department).exists())


@rules.predicate
def is_owner(user: User, obj: Any) -> bool:
    """Propriétaire de l'objet (attribut ``owner``) : l'étudiant pour ses traces, son PAÉ…"""
    return obj is not None and user.is_authenticated and getattr(obj, "owner_id", None) == user.pk
