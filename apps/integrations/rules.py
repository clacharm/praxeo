"""Règles : seul le directeur des études du département lance une synchronisation."""

from __future__ import annotations

import rules

from apps.authz.rules import is_director_of

rules.add_perm("integrations.change_connector", is_director_of)
