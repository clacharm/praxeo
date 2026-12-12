"""Qui voit quelles tâches : comme les traces de la situation."""

from __future__ import annotations

from typing import Any

from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import SITUATION_STAFF, Role, ScopeType
from apps.core.models import User
from apps.organization.scopes import followed_enrollments
from apps.teams.models import TeamMember


def scope_tasks(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """L'étudiant et les membres de son équipe ; le directeur du département de la situation ; l'équipe de la situation ;
    le référent PAÉ qui suit l'étudiant."""
    roles = RoleAssignment.objects.active().filter(user=user)
    staff_of = roles.filter(
        role__in=SITUATION_STAFF,
        scope_type=ScopeType.SITUATION,
        scope_id=OuterRef("situation_id"),
        department_id=OuterRef("situation__department_id"),
    )
    followed = followed_enrollments(user, (Role.PAE_REFERENT,)).values("student")
    teammates = TeamMember.objects.filter(team=OuterRef("team_id"))
    return qs.filter(
        Q(owner=user)
        | Q(Exists(teammates.filter(student=user)))
        | Q(Exists(teammates.filter(student__in=followed)))
        | Q(situation__department__in=roles.filter(role=Role.DIRECTOR).values("department"))
        | Q(Exists(staff_of))
        | Q(owner__in=followed)
    )
