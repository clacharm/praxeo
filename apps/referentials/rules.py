"""Règles : seul l'administrateur saisit le référentiel (ajout, correction, suppression d'un ajout local)."""

from __future__ import annotations

import rules

from .editing import administers_referential

for model in (
    "programme",
    "track",
    "competence",
    "level",
    "learningoutcome",
    "essentialcomponent",
    "professionalsituation",
):
    for action in ("add", "change", "delete"):
        rules.add_perm(f"referentials.{action}_{model}", administers_referential)
