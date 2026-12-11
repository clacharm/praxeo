"""Règles d'écriture du carnet : l'étudiant, pour ses propres tâches."""

from __future__ import annotations

import rules

from apps.authz.rules import is_owner
from apps.traces.rules import is_student

rules.add_perm("logbook.add_task", is_owner & is_student)
rules.add_perm("logbook.change_task", is_owner)
rules.add_perm("logbook.delete_task", is_owner)
