"""Règles d'écriture des traces : l'étudiant propriétaire seul."""

from __future__ import annotations

import rules

from apps.authz.rules import is_owner
from apps.core.models import User


@rules.predicate
def is_student(user: User) -> bool:
    return bool(user.is_authenticated and user.is_student)


rules.add_perm("traces.add_trace", is_owner & is_student)
rules.add_perm("traces.change_trace", is_owner)
rules.add_perm("traces.delete_trace", is_owner)
