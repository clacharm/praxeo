"""Qui voit quels PAÉ et quelles preuves."""

from __future__ import annotations

from typing import Any

from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import Role, ScopeType
from apps.core.models import User
from apps.organization.scopes import followed_enrollments
from apps.traces.models import StoredFile

from .models import Portfolio, Proof


def scope_portfolios(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """L'étudiant ; le directeur et le référent PAÉ qui le suivent ; le responsable de la compétence,
    pour les étudiants inscrits dans le département de son affectation."""
    lead_of = RoleAssignment.objects.active().filter(
        user=user,
        role=Role.COMPETENCE_LEAD,
        scope_type=ScopeType.COMPETENCE,
        scope_id=OuterRef("competence_id"),
        department__semesters__enrollments__student=OuterRef("student_id"),
    )
    followed_students = followed_enrollments(user, (Role.PAE_REFERENT,)).values("student")
    return qs.filter(Q(student=user) | Q(student__in=followed_students) | Q(Exists(lead_of)))


def scope_proofs(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Les preuves des PAÉ visibles ; pour un responsable de situation, celles dont la trace vient de sa situation."""
    situation_lead = RoleAssignment.objects.active().filter(
        user=user,
        role=Role.SITUATION_LEAD,
        scope_type=ScopeType.SITUATION,
        scope_id=OuterRef("trace__situation_id"),
        department_id=OuterRef("trace__situation__department_id"),
    )
    visible = scope_portfolios(user, Portfolio.objects.all()).values("pk")
    return qs.filter(trace__deleted_at__isnull=True).filter(Q(portfolio__in=visible) | Q(Exists(situation_lead)))


def proof_file_referent(user: User, stored: StoredFile) -> bool:
    """Les fichiers d'une trace sont lisibles par qui voit une preuve qui l'utilise."""
    return bool(scope_proofs(user, Proof.objects.filter(trace__files__stored_file=stored)).exists())
