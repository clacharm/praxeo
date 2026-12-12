"""Film de la progression : chaque évaluation publiée est une image, rejouée dans l'ordre, avec sa version de grille.

L'état des AC après chaque image suit la règle du PAÉ (``services.outcome_progress``) : le dernier niveau publié compte,
sauf une régression annulée par le responsable de compétence, qui laisse le niveau validé en place.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .models import Assessment, RegressionDecision


def _rating(definition: dict[str, Any] | None, key: str, given: dict[str, Any]) -> dict[str, Any]:
    """Une note, avec le libellé et le mode du critère dans la version de grille de l'évaluation."""
    definition = definition or {}
    return {
        "key": key,
        "label": definition.get("label", key),
        "mode": definition.get("mode", "levels"),
        "block": definition.get("block", ""),
        "scale": definition.get("scale"),
        "level": given.get("level", ""),
        "observed": given.get("observed"),
        "value": given.get("value"),
    }


def build_film(assessments: Iterable[Assessment]) -> dict[str, Any]:
    """Images du film, dans l'ordre de publication, et les AC qui y apparaissent (par compétence)."""
    frames: list[dict[str, Any]] = []
    outcomes: dict[Any, Any] = {}
    state: dict[str, str] = {}
    previous_grid: Any = None
    for assessment in assessments:
        content = assessment.grid_version.content if assessment.grid_version else {}
        criteria = {c["key"]: c for c in content.get("criteria", [])}
        observables = {g["outcome"]: {c["key"]: c for c in g["criteria"]} for g in content.get("observables", [])}
        changes = []
        for line in sorted(assessment.outcome_lines.all(), key=lambda line: line.outcome.code):
            code = line.outcome.code
            outcomes[line.outcome_id] = line.outcome
            counted = line.regression_decision != RegressionDecision.OVERRULED
            changes.append(
                {
                    "outcome": code,
                    "previous": state.get(code, ""),
                    "level": line.level,
                    "counted": counted,
                    "regression": line.regression,
                    "regression_decision": line.regression_decision,
                    "comment": line.comment,
                    "observations": [
                        _rating(observables.get(code, {}).get(o["key"]), o["key"], o) for o in line.observations
                    ],
                }
            )
            if counted:
                state[code] = line.level
        order = list(criteria)
        rated = sorted(
            assessment.criteria.all(),
            key=lambda c: (order.index(c.criterion) if c.criterion in order else len(order), c.criterion),
        )
        grid = assessment.grid_version_id
        frames.append(
            {
                "assessment": assessment.pk,
                "date": assessment.published_at,
                "situation": assessment.situation,
                "assessors": list(assessment.assessors.all()),
                "grid_version": assessment.grid_version,
                "grid_changed": bool(frames) and grid != previous_grid,
                "changes": changes,
                "criteria": [
                    _rating(
                        criteria.get(c.criterion),
                        c.criterion,
                        {"level": c.level, "observed": c.observed, "value": c.value},
                    )
                    for c in rated
                ],
                "state": [{"outcome": code, "level": level} for code, level in sorted(state.items())],
                "comment": assessment.comment,
            }
        )
        previous_grid = grid
    ordered = sorted(outcomes.values(), key=lambda o: (o.level.competence.number, o.level.number, o.code))
    return {"outcomes": ordered, "frames": frames}
