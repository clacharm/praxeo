"""Règles d'écriture des situations."""

from __future__ import annotations

from typing import Any

import rules

from apps.authz.roles import SITUATION_STAFF, Role, ScopeType
from apps.authz.rules import active_roles, is_director_of, is_owner
from apps.core.models import User


@rules.predicate
def is_personal(user: User, situation: Any) -> bool:
    return bool(getattr(situation, "is_personal", False))


@rules.predicate
def is_situation_lead(user: User, situation: Any) -> bool:
    """Responsable de cette situation, dans son département."""
    if situation is None or not user.is_authenticated:
        return False
    return bool(
        active_roles(user)
        .filter(
            role=Role.SITUATION_LEAD,
            scope_type=ScopeType.SITUATION,
            scope_id=situation.pk,
            department=situation.department_id,
        )
        .exists()
    )


@rules.predicate
def teaches_situation(user: User, situation: Any) -> bool:
    """Architecte ou enseignant de cette situation, dans son département."""
    if situation is None or not user.is_authenticated:
        return False
    return bool(
        active_roles(user)
        .filter(
            role__in=SITUATION_STAFF,
            scope_type=ScopeType.SITUATION,
            scope_id=situation.pk,
            department=situation.department_id,
        )
        .exists()
    )


rules.add_perm("situations.add_situation", (is_personal & is_owner) | (~is_personal & is_director_of))
rules.add_perm(
    "situations.change_situation", (is_personal & is_owner) | (~is_personal & (is_director_of | is_situation_lead))
)
rules.add_perm("situations.delete_situation", (is_personal & is_owner) | (~is_personal & is_director_of))
