"""Règles d'écriture du carnet : l'étudiant pour son carnet ; chaque membre pour le tableau de son équipe."""

from __future__ import annotations

from typing import Any

import rules

from apps.authz.rules import is_owner
from apps.core.models import User
from apps.traces.rules import is_student


@rules.predicate
def on_board(user: User, task: Any) -> bool:
    """Membre de l'équipe de la tâche ; sans équipe, son auteur."""
    if task is None:
        return False
    if task.team_id:
        return bool(task.team.memberships.filter(student=user).exists())
    return bool(task.owner_id == user.pk)


rules.add_perm("logbook.add_task", is_owner & is_student)
rules.add_perm("logbook.change_task", on_board)
rules.add_perm("logbook.delete_task", on_board)
