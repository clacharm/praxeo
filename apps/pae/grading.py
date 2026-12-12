"""Noter un critère ou un observable selon la grille de l'évaluation : un niveau, observé ou non, ou un curseur."""

from __future__ import annotations

from typing import Any

from apps.core.models import Department, User
from apps.grids.models import GridVersion
from apps.organization.scopes import current_enrollment
from apps.situations.models import Situation

from .models import Level


class RatingError(ValueError):
    pass


def rate(definition: dict[str, Any], given: dict[str, Any]) -> dict[str, Any]:
    """Note conforme au mode du critère : ``{level, observed, value}``, les deux champs inutiles vidés."""
    label = definition["label"]
    mode = definition.get("mode", "levels")
    if mode == "levels":
        if given.get("level") not in Level.values:
            raise RatingError(f"« {label} » se note sur les quatre niveaux.")
        return {"level": given["level"], "observed": None, "value": None}
    if mode == "binary":
        if not isinstance(given.get("observed"), bool):
            raise RatingError(f"« {label} » se note observé ou non observé.")
        return {"level": "", "observed": given["observed"], "value": None}
    scale = definition["scale"]
    value = given.get("value")
    if not isinstance(value, int) or not scale["min"] <= value <= scale["max"]:
        raise RatingError(f"« {label} » se note sur le curseur, de {scale['min']} à {scale['max']}.")
    return {"level": "", "observed": None, "value": value}


def criteria_of(version: GridVersion) -> dict[str, dict[str, Any]]:
    return {c["key"]: c for c in version.content.get("criteria", [])}


def observables_of(version: GridVersion, outcome_code: str) -> dict[str, dict[str, Any]]:
    for group in version.content.get("observables", []):
        if group["outcome"] == outcome_code:
            return {c["key"]: c for c in group["criteria"]}
    return {}


def department_for(student: User, situation: Situation | None) -> Department | None:
    """Département de l'évaluation : celui de la situation, sinon celui de l'inscription en cours de l'étudiant."""
    if situation is not None:
        return situation.department
    enrollment = current_enrollment(student)
    return enrollment.semester.department if enrollment else None
