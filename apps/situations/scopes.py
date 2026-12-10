"""Qui voit quelles situations."""

from __future__ import annotations

from typing import Any

from django.db.models import Q, QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role
from apps.core.models import User
from apps.organization.models import Enrollment
from apps.organization.scopes import followed_enrollments

from .models import Situation


def scope_situations(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Institutionnelles : tout rôle du département, et les étudiants inscrits au semestre.
    Personnelles : l'étudiant, le directeur du département, et le référent PAÉ qui suit l'étudiant."""
    roles = RoleAssignment.objects.active().filter(user=user)
    my_semesters = Enrollment.objects.filter(student=user, status=Enrollment.Status.ACTIVE).values("semester")
    followed_students = followed_enrollments(user, (Role.PAE_REFERENT,)).values("student")
    institutional = Q(origin=Situation.Origin.INSTITUTIONAL) & (
        Q(department__in=roles.values("department")) | Q(semester__in=my_semesters)
    )
    personal = Q(origin=Situation.Origin.PERSONAL) & (
        Q(owner=user)
        | Q(department__in=roles.filter(role=Role.DIRECTOR).values("department"))
        | Q(owner__in=followed_students)
    )
    return qs.filter(institutional | personal)
