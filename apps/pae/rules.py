"""Règles d'écriture des preuves : l'étudiant, dans ses PAÉ."""

from __future__ import annotations

import rules

from apps.authz.rules import is_owner
from apps.traces.rules import is_student

rules.add_perm("pae.add_proof", is_owner & is_student)
rules.add_perm("pae.change_proof", is_owner)
rules.add_perm("pae.delete_proof", is_owner)
