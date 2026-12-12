"""Qui voit les demandes et les PAÉ finaux."""

from __future__ import annotations

from typing import Any

from django.db.models import Q, QuerySet

from apps.authz.models import RoleAssignment
from apps.core.models import User
from apps.organization.models import Enrollment
from apps.pae.scopes import followed_students


def scope_requests(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Tout rôle du département ; l'étudiant, les demandes de ses semestres."""
    departments = RoleAssignment.objects.active().filter(user=user).values("department")
    semesters = Enrollment.objects.filter(student=user, status=Enrollment.Status.ACTIVE).values("semester")
    return qs.filter(Q(department__in=departments) | Q(semester__in=semesters))


def scope_finals(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """L'étudiant, et qui suit son PAÉ."""
    return qs.filter(Q(student=user) | Q(student__in=followed_students(user)))
