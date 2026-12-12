"""Règles d'écriture des équipes : les étudiants de la SAÉ forment la leur ; l'équipe de la SAÉ corrige."""

from __future__ import annotations

from typing import Any

import rules

from apps.core.models import User
from apps.traces.scopes import can_deposit

from .access import is_member, manages


@rules.predicate
def manages_team(user: User, team: Any) -> bool:
    return team is not None and manages(user, team.situation)


@rules.predicate
def in_audience(user: User, team: Any) -> bool:
    """Étudiant du public de la situation (une équipe ne se forme pas dans une situation personnelle)."""
    return team is not None and not team.situation.is_personal and can_deposit(user, team.situation)


@rules.predicate
def member_of(user: User, team: Any) -> bool:
    return team is not None and is_member(user, team)


rules.add_perm("teams.add_team", manages_team | in_audience)
rules.add_perm("teams.change_team", manages_team | member_of)
rules.add_perm("teams.delete_team", manages_team)
