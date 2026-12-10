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


rules.add_perm("pae.add_proof", is_owner & is_student)
rules.add_perm("pae.change_proof", is_owner)
rules.add_perm("pae.delete_proof", is_owner)

rules.add_perm("pae.add_assessment", is_assessor & may_assess)
rules.add_perm("pae.change_assessment", is_assessor & is_draft)
rules.add_perm("pae.delete_assessment", is_assessor & is_draft)

rules.add_perm("pae.add_positioning", is_owner & is_student)
