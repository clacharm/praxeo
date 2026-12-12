"""Règles d'écriture des grilles : l'auteur, ou le directeur et l'administrateur du département."""

from __future__ import annotations

from typing import Any

import rules

from apps.core.models import User

from .access import in_team, is_author_in, manages
from .models import Grid, GridVersion


def can_edit_grid(user: User, grid: Grid) -> bool:
    if grid.author_id is not None and grid.author_id == user.pk and is_author_in(user, grid.department):
        return True
    return manages(user, grid.department)


@rules.predicate
def may_create(user: User, grid: Grid) -> bool:
    if not is_author_in(user, grid.department):
        return False
    return grid.situation is None or in_team(user, grid.situation)


@rules.predicate
def may_edit(user: User, grid: Grid) -> bool:
    return can_edit_grid(user, grid)


@rules.predicate
def never_published(user: User, grid: Grid) -> bool:
    return not grid.is_default and not grid.versions.filter(published_at__isnull=False).exists()


@rules.predicate
def editable_draft(user: User, version: GridVersion) -> bool:
    return version.is_draft and can_edit_grid(user, version.grid)


@rules.predicate
def later_draft(user: Any, version: GridVersion) -> bool:
    """Un brouillon de nouvelle version s'abandonne ; la version 1 part avec sa grille."""
    return version.number > 1


rules.add_perm("grids.add_grid", may_create)
rules.add_perm("grids.change_grid", may_edit)
rules.add_perm("grids.delete_grid", may_edit & never_published)
rules.add_perm("grids.change_gridversion", editable_draft)
rules.add_perm("grids.delete_gridversion", editable_draft & later_draft)
