"""Qui voit quelles situations."""

from __future__ import annotations

from typing import Any

from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role
from apps.core.models import User
from apps.organization.models import Enrollment, Group
from apps.organization.scopes import followed_enrollments

from .models import Situation


def reaching(student: User) -> Q:
    """Situations institutionnelles ouvertes à l'étudiant : un semestre où il est inscrit (actif), et
    tout le semestre si aucun public n'est choisi, sinon un de ses groupes ou lui-même dans la liste."""
    active = Enrollment.objects.filter(student=student, status=Enrollment.Status.ACTIVE)
    my_groups = Group.objects.filter(enrollments__in=active).values("pk")
    groups = Situation.audience_groups.through.objects.filter(situation=OuterRef("pk"))
    students = Situation.audience_students.through.objects.filter(situation=OuterRef("pk"))
    return (
        Q(origin=Situation.Origin.INSTITUTIONAL)
        & Q(semester__in=active.values("semester"))
        & (
            (~Exists(groups) & ~Exists(students))
            | Q(Exists(groups.filter(group__in=my_groups)))
            | Q(Exists(students.filter(user=student)))
        )
    )


def scope_situations(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Institutionnelles : tout rôle du département, et les étudiants de leur public (``reaching``).
    Personnelles : l'étudiant, le directeur du département, et le référent PAÉ qui suit l'étudiant."""
    roles = RoleAssignment.objects.active().filter(user=user)
    followed_students = followed_enrollments(user, (Role.PAE_REFERENT,)).values("student")
    institutional = (
        Q(origin=Situation.Origin.INSTITUTIONAL) & Q(department__in=roles.values("department"))
    ) | reaching(user)
    personal = Q(origin=Situation.Origin.PERSONAL) & (
        Q(owner=user)
        | Q(department__in=roles.filter(role=Role.DIRECTOR).values("department"))
        | Q(owner__in=followed_students)
    )
    return qs.filter(institutional | personal)
