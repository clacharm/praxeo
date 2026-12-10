"""Fonctions de périmètre : qui voit quels semestres, groupes et inscriptions."""

from __future__ import annotations

from typing import Any

from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role, ScopeType
from apps.core.models import User

from .models import Enrollment

# Rôles qui suivent des étudiants, selon un périmètre département, semestre ou groupe.
FOLLOWING_ROLES = (Role.PAE_REFERENT, Role.PPP_TEACHER)


def _own_enrollments(user: User) -> QuerySet[Enrollment]:
    return Enrollment.objects.filter(student=user)


def scope_semesters(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Tout rôle du département ; l'étudiant, ses semestres."""
    departments = RoleAssignment.objects.active().filter(user=user).values("department")
    return qs.filter(Q(department__in=departments) | Q(pk__in=_own_enrollments(user).values("semester")))


def scope_groups(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Tout rôle du département ; l'étudiant, ses groupes."""
    departments = RoleAssignment.objects.active().filter(user=user).values("department")
    own_groups = Enrollment.groups.through.objects.filter(enrollment__student=user).values("group")
    return qs.filter(Q(semester__department__in=departments) | Q(pk__in=own_groups))


def scope_enrollments(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Directeur : son département. Référent PAÉ et enseignant de PPP : leur périmètre. Étudiant : lui-même."""
    roles = RoleAssignment.objects.active().filter(user=user)
    following = roles.filter(role__in=FOLLOWING_ROLES)
    whole_departments = roles.filter(
        Q(role=Role.DIRECTOR) | Q(role__in=FOLLOWING_ROLES, scope_type=ScopeType.DEPARTMENT)
    )
    # Un périmètre semestre ou groupe ne vaut que dans le département de l'affectation.
    on_semester = following.filter(
        scope_type=ScopeType.SEMESTER,
        scope_id=OuterRef("semester_id"),
        department_id=OuterRef("semester__department_id"),
    )
    on_group = following.filter(
        scope_type=ScopeType.GROUP,
        scope_id=OuterRef("group_id"),
        department_id=OuterRef("group__semester__department_id"),
    )
    in_groups = Enrollment.groups.through.objects.filter(Exists(on_group)).values("enrollment")
    return qs.filter(
        Q(student=user)
        | Q(semester__department__in=whole_departments.values("department"))
        | Q(Exists(on_semester))
        | Q(pk__in=in_groups)
    )
