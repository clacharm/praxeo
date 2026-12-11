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


def followed_enrollments(user: User, roles: tuple[str, ...] = FOLLOWING_ROLES) -> QuerySet[Enrollment]:
    """Inscriptions que l'utilisateur suit au titre d'un rôle : directeur (département entier),
    ou l'un des ``roles`` selon son périmètre (département, semestre, groupe)."""
    assignments = RoleAssignment.objects.active().filter(user=user)
    following = assignments.filter(role__in=roles)
    whole_departments = assignments.filter(Q(role=Role.DIRECTOR) | Q(role__in=roles, scope_type=ScopeType.DEPARTMENT))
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
    return Enrollment.objects.filter(
        Q(semester__department__in=whole_departments.values("department"))
        | Q(Exists(on_semester))
        | Q(pk__in=in_groups)
    )


def scope_enrollments(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Directeur : son département. Référent PAÉ et enseignant de PPP : leur périmètre. Équipe d'une situation :
    les étudiants de son public (leur fiche). Étudiant : lui-même."""
    from apps.situations.audience import taught_students  # les situations dépendent de l'organisation

    return qs.filter(
        Q(student=user) | Q(pk__in=followed_enrollments(user).values("pk")) | Q(student__in=taught_students(user))
    )


def current_enrollment(student: User) -> Enrollment | None:
    """Inscription active la plus récente de l'étudiant (année, puis numéro de semestre)."""
    return (
        Enrollment.objects.filter(student=student, status=Enrollment.Status.ACTIVE)
        .select_related("semester__department", "semester__programme")
        .order_by("-semester__academic_year__start", "-semester__number")
        .first()
    )
