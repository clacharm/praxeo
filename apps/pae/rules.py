"""Règles d'écriture : preuves et positionnements par l'étudiant ; évaluations par leurs co-évaluateurs."""

from __future__ import annotations

from typing import Any

import rules

from apps.authz.rules import is_owner
from apps.core.models import User
from apps.traces.rules import is_student


@rules.predicate
def is_assessor(user: User, assessment: Any) -> bool:
    return assessment is not None and assessment.assessors.filter(pk=user.pk).exists()


@rules.predicate
def is_draft(user: User, assessment: Any) -> bool:
    return assessment is not None and assessment.published_at is None


@rules.predicate
def may_assess(user: User, assessment: Any) -> bool:
    from .assessment import can_assess

    return assessment is not None and can_assess(user, assessment.student, assessment.situation)


@rules.predicate
def judges_regression(user: User, line: Any) -> bool:
    """Responsable de la compétence de l'AC dans un département de l'étudiant, régression en attente."""
    from .assessment import led_competences
    from .models import RegressionDecision

    return (
        line is not None
        and line.regression_decision == RegressionDecision.PENDING
        and led_competences(user, line.assessment.student).filter(scope_id=line.outcome.level.competence_id).exists()
    )


@rules.predicate
def is_editable_proof(user: User, proof: Any) -> bool:
    """Brouillon ou à retravailler : ni pendant l'examen, ni après validation."""
    return proof is not None and proof.is_editable


@rules.predicate
def never_submitted(user: User, proof: Any) -> bool:
    """Une preuve soumise une fois garde son historique : elle ne se supprime plus."""
    return proof is not None and not proof.events.exists()


rules.add_perm("pae.add_proof", is_owner & is_student)
rules.add_perm("pae.change_proof", is_owner & is_editable_proof)
rules.add_perm("pae.delete_proof", is_owner & never_submitted)

rules.add_perm("pae.add_assessment", is_assessor & may_assess)
rules.add_perm("pae.change_assessment", is_assessor & is_draft)
rules.add_perm("pae.delete_assessment", is_assessor & is_draft)

rules.add_perm("pae.add_positioning", is_owner & is_student)
rules.add_perm("pae.change_outcomeassessment", judges_regression)
