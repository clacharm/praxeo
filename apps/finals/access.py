"""Qui fait quoi sur le PAÉ final."""

from __future__ import annotations

from typing import Any

from apps.authz.roles import Role
from apps.authz.rules import is_director_of
from apps.core.models import User
from apps.organization.scopes import followed_enrollments


def can_unlock(user: User, final: Any) -> bool:
    """Le directeur des études du département, ou le référent PAÉ qui suit l'étudiant."""
    if is_director_of(user, final.request):
        return True
    referent = followed_enrollments(user, (Role.PAE_REFERENT,))
    return bool(referent.filter(student=final.student_id, semester=final.request.semester_id).exists())
