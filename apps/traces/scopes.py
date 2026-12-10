"""Qui voit quelles traces, et où un étudiant peut déposer."""

from __future__ import annotations

from typing import Any

from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role, ScopeType
from apps.core.models import User
from apps.organization.models import Enrollment
from apps.organization.scopes import followed_enrollments
from apps.situations.models import Situation

from .models import StoredFile, Trace


def scope_traces(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Propriétaire ; directeur du département de la situation ; responsable de la situation ;
    référent PAÉ qui suit l'étudiant. Une trace supprimée n'est vue de personne."""
    roles = RoleAssignment.objects.active().filter(user=user)
    lead_of = roles.filter(
        role=Role.SITUATION_LEAD,
        scope_type=ScopeType.SITUATION,
        scope_id=OuterRef("situation_id"),
        department_id=OuterRef("situation__department_id"),
    )
    followed_students = followed_enrollments(user, (Role.PAE_REFERENT,)).values("student")
    return qs.filter(deleted_at__isnull=True).filter(
        Q(owner=user)
        | Q(situation__department__in=roles.filter(role=Role.DIRECTOR).values("department"))
        | Q(Exists(lead_of))
        | Q(owner__in=followed_students)
    )


def can_deposit(student: User, situation: Situation) -> bool:
    """Ses situations personnelles, ou une situation institutionnelle d'un semestre où il est inscrit (actif)."""
    if not student.is_student:
        return False
    if situation.is_personal:
        return situation.owner_id == student.pk
    return Enrollment.objects.filter(
        student=student, semester__situations=situation, status=Enrollment.Status.ACTIVE
    ).exists()


def trace_file_referent(user: User, stored: StoredFile) -> bool:
    """Les fichiers d'une trace sont lisibles par qui voit la trace."""
    traces = scope_traces(user, Trace.objects.filter(files__stored_file=stored))
    return bool(traces.exists())
