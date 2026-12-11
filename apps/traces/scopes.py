"""Qui voit quelles traces, et où un étudiant peut déposer."""

from __future__ import annotations

from typing import Any

from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import SITUATION_STAFF, Role, ScopeType
from apps.core.models import User
from apps.organization.scopes import followed_enrollments
from apps.situations.models import Situation
from apps.situations.scopes import reaching

from .models import StoredFile, Trace


def scope_traces(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Propriétaire ; directeur du département de la situation ; architecte ou enseignant de la situation ;
    référent PAÉ qui suit l'étudiant. Une trace supprimée n'est vue de personne."""
    roles = RoleAssignment.objects.active().filter(user=user)
    lead_of = roles.filter(
        role__in=SITUATION_STAFF,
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
    """Ses situations personnelles, ou une situation institutionnelle dont il fait partie du public."""
    if not student.is_student:
        return False
    if situation.is_personal:
        return situation.owner_id == student.pk
    return Situation.objects.filter(reaching(student), pk=situation.pk).exists()


def trace_file_referent(user: User, stored: StoredFile) -> bool:
    """Les fichiers d'une trace sont lisibles par qui voit la trace."""
    traces = scope_traces(user, Trace.objects.filter(files__stored_file=stored))
    return bool(traces.exists())
