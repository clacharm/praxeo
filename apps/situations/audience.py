"""Étudiants concernés par une situation."""

from __future__ import annotations

from typing import Any

from django.db.models import Q, QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import SITUATION_STAFF, ScopeType
from apps.core.models import User
from apps.organization.models import Enrollment

from .models import Situation


def situation_students(situation: Situation) -> QuerySet[Any]:
    """Personnelle : son auteur. Institutionnelle : les inscrits actifs du semestre, restreints au public
    (groupes ou étudiants choisis) s'il y en a un. Même règle que ``scopes.reaching``, vue de la situation."""
    if situation.is_personal:
        return User.objects.filter(pk=situation.owner_id or 0)
    active = Enrollment.objects.filter(semester=situation.semester_id, status=Enrollment.Status.ACTIVE)
    groups = situation.audience_groups.all()
    chosen = situation.audience_students.all()
    if groups.exists() or chosen.exists():
        active = active.filter(Q(groups__in=groups) | Q(student__in=chosen))
    return User.objects.filter(pk__in=active.values("student")).distinct()


def taught_students(user: User) -> QuerySet[Any]:
    """Étudiants (clés) du public des situations dont l'utilisateur est architecte ou enseignant."""
    staffed = RoleAssignment.objects.active().filter(
        user=user, role__in=SITUATION_STAFF, scope_type=ScopeType.SITUATION
    )
    situations = Situation.objects.filter(
        pk__in=staffed.values("scope_id"), department__in=staffed.values("department")
    ).prefetch_related("audience_groups", "audience_students")
    keys: set[int] = set()
    for situation in situations:
        keys.update(situation_students(situation).values_list("pk", flat=True))
    return User.objects.filter(pk__in=keys).values("pk")
