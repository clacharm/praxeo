"""Qui gère les équipes d'une situation : son responsable (ou le directeur) et ses enseignants."""

from __future__ import annotations

from typing import Any

from apps.core.models import User
from apps.situations.rules import teaches_situation


def manages(user: User, situation: Any) -> bool:
    return bool(user.has_perm("situations.change_situation", situation) or teaches_situation(user, situation))


def is_member(user: User, team: Any) -> bool:
    return bool(team.memberships.filter(student=user).exists())
