"""Périmètre : le directeur des études voit les connecteurs et synchronisations de son département."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role
from apps.core.models import User


def _directed(user: User) -> QuerySet[Any]:
    return RoleAssignment.objects.active().filter(user=user, role=Role.DIRECTOR).values("department")


def scope_connectors(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    return qs.filter(department__in=_directed(user))


def scope_sync_runs(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    return qs.filter(connector__department__in=_directed(user))
