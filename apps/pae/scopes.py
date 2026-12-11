"""Qui voit quels PAÉ et quelles preuves."""

from __future__ import annotations

from typing import Any

from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.authz.models import RoleAssignment
from apps.authz.roles import SITUATION_STAFF, Role, ScopeType
from apps.core.models import User
from apps.organization.models import Enrollment
from apps.organization.scopes import followed_enrollments
from apps.situations.audience import taught_students
from apps.traces.models import StoredFile

from .models import Assessment, Portfolio, Proof, ProofTrace
from .proofs import SHARED_STATES, department_students, review_roles


def scope_portfolios(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """L'étudiant ; le directeur et le référent PAÉ qui le suivent ; le responsable de la compétence,
    pour les étudiants inscrits dans le département de son affectation ; l'architecte et les enseignants
    d'une situation, pour les étudiants de son public."""
    lead_of = RoleAssignment.objects.active().filter(
        user=user,
        role=Role.COMPETENCE_LEAD,
        scope_type=ScopeType.COMPETENCE,
        scope_id=OuterRef("competence_id"),
        department__semesters__enrollments__student=OuterRef("student_id"),
    )
    followed_students = followed_enrollments(user, (Role.PAE_REFERENT,)).values("student")
    return qs.filter(
        Q(student=user) | Q(student__in=followed_students) | Q(student__in=taught_students(user)) | Q(Exists(lead_of))
    )


def scope_proofs(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Les preuves des PAÉ visibles ; pour l'équipe d'une situation, celles dont une trace vient de sa situation.
    Une preuve soumise (ou examinée) est vue de tous les personnels du département de l'étudiant.
    Une preuve dont toutes les traces sont supprimées n'est plus montrée."""
    situation_staff = review_roles(user, "trace__situation")
    alive = ProofTrace.objects.filter(proof=OuterRef("pk"), trace__deleted_at__isnull=True)
    visible = scope_portfolios(user, Portfolio.objects.all()).values("pk")
    shared = Q(state__in=SHARED_STATES, portfolio__student__in=department_students(user))
    return qs.filter(Exists(alive)).filter(
        Q(portfolio__in=visible) | Q(Exists(alive.filter(Exists(situation_staff)))) | shared
    )


def proof_file_referent(user: User, stored: StoredFile) -> bool:
    """Les fichiers d'une trace sont lisibles par qui voit une preuve qui l'utilise."""
    return bool(scope_proofs(user, Proof.objects.filter(traces__files__stored_file=stored)).exists())


def followed_students(user: User) -> QuerySet[Any]:
    """Étudiants dont l'utilisateur suit le PAÉ : directeur et référent PAÉ selon leur périmètre,
    responsable de compétence dans son département, équipe d'une situation pour son public."""
    lead_departments = (
        RoleAssignment.objects.active()
        .filter(user=user, role=Role.COMPETENCE_LEAD, scope_type=ScopeType.COMPETENCE)
        .values("department")
    )
    followed = followed_enrollments(user, (Role.PAE_REFERENT,)).values("student")
    led = Enrollment.objects.filter(semester__department__in=lead_departments).values("student")
    return User.objects.filter(Q(pk__in=followed) | Q(pk__in=led) | Q(pk__in=taught_students(user))).values("pk")


def scope_assessments(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Brouillon : ses co-évaluateurs. Publiée : l'étudiant, qui suit son PAÉ, et l'équipe de la situation."""
    situation_lead = RoleAssignment.objects.active().filter(
        user=user,
        role__in=SITUATION_STAFF,
        scope_type=ScopeType.SITUATION,
        scope_id=OuterRef("situation_id"),
        department_id=OuterRef("situation__department_id"),
    )
    among_assessors = Assessment.assessors.through.objects.filter(assessment=OuterRef("pk"), user=user)
    published = Q(published_at__isnull=False) & (
        Q(student=user) | Q(student__in=followed_students(user)) | Q(Exists(situation_lead))
    )
    return qs.filter(Q(Exists(among_assessors)) | published)


def scope_positionings(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """L'étudiant, et qui suit son PAÉ."""
    return qs.filter(Q(student=user) | Q(student__in=followed_students(user)))


def competence_lead_of_line(user: User) -> Exists:
    """Responsable de la compétence de l'AC, dans un département où l'étudiant est inscrit."""
    return Exists(
        RoleAssignment.objects.active().filter(
            user=user,
            role=Role.COMPETENCE_LEAD,
            scope_type=ScopeType.COMPETENCE,
            scope_id=OuterRef("outcome__level__competence_id"),
            department__semesters__enrollments__student=OuterRef("assessment__student_id"),
        )
    )


def scope_regressions(user: User, qs: QuerySet[Any]) -> QuerySet[Any]:
    """Régressions publiées : le responsable de la compétence (qui tranche) et le directeur de l'étudiant."""
    directed = followed_enrollments(user, ()).values("student")
    return qs.filter(regression=True, assessment__published_at__isnull=False).filter(
        Q(competence_lead_of_line(user)) | Q(assessment__student__in=directed)
    )
