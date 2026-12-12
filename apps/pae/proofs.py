"""Circuit d'une preuve : l'étudiant la soumet, un enseignant d'une SAÉ de ses traces la valide ou la renvoie,
et peut la dévalider ensuite.

Chaque étape est un ``ProofEvent`` : l'historique s'ajoute, il n'est jamais réécrit.
"""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.db.models import Exists, OuterRef, Q, QuerySet
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.authz.models import RoleAssignment
from apps.authz.roles import SITUATION_STAFF, ScopeType
from apps.core.models import User
from apps.organization.models import Enrollment

from .models import Proof, ProofEvent, ProofTrace

State = Proof.State
Kind = ProofEvent.Kind
# États qui sortent du brouillon : la preuve a été montrée à l'équipe.
SHARED_STATES = (State.SUBMITTED, State.VALIDATED, State.REWORK)

# Degré de preuve d'un AC, selon le nombre de preuves validées qui le visent : une seule, c'est faible ; quatre, fort.
STRENGTH_THRESHOLDS = (("strong", 4), ("medium", 2), ("weak", 1))


STRENGTH_LABELS = {"none": "non prouvé", "weak": "faible", "medium": "moyen", "strong": "fort"}


def proof_strength(validated: int) -> str:
    """``none``, ``weak``, ``medium`` ou ``strong``."""
    return next((name for name, least in STRENGTH_THRESHOLDS if validated >= least), "none")


def review_roles(user: User, trace_situation: str) -> QuerySet[Any]:
    """Rôles de l'utilisateur dans l'équipe de la situation de ``trace_situation`` (référence à la trace)."""
    return RoleAssignment.objects.active().filter(
        user_id=user.pk,  # sans utilisateur (génération du schéma) : aucun rôle
        role__in=SITUATION_STAFF,
        scope_type=ScopeType.SITUATION,
        scope_id=OuterRef(f"{trace_situation}_id"),
        department_id=OuterRef(f"{trace_situation}__department_id"),
    )


def in_review_team(user: User) -> Exists:
    """Une trace vivante de la preuve vient d'une SAÉ dont l'utilisateur est l'équipe (responsable, enseignants)."""
    staffed = ProofTrace.objects.filter(proof=OuterRef("pk"), trace__deleted_at__isnull=True).filter(
        Exists(review_roles(user, "trace__situation"))
    )
    return Exists(staffed)


def reviewable(user: User) -> Q:
    """Preuves qu'un utilisateur peut examiner : de l'équipe d'une SAÉ de ses traces, et pas les siennes."""
    return Q(in_review_team(user)) & ~Q(portfolio__student=user)


def can_review(user: User, proof: Proof) -> bool:
    return bool(Proof.objects.filter(pk=proof.pk).filter(reviewable(user)).exists())


def my_group_students(user: User) -> QuerySet[Any]:
    """Étudiants inscrits dans un groupe que l'utilisateur a coché dans « Mes groupes »."""
    return Enrollment.objects.filter(status=Enrollment.Status.ACTIVE, groups__followers__teacher=user).values("student")


def department_students(user: User) -> QuerySet[Any]:
    """Étudiants inscrits dans un département où l'utilisateur a un rôle actif."""
    departments = RoleAssignment.objects.active().filter(user=user).values("department")
    return Enrollment.objects.filter(semester__department__in=departments).values("student")


def snapshot(proof: Proof) -> dict[str, Any]:
    """Ce que l'enseignant examine : la preuve et ses traces, telles qu'au moment de la soumission."""
    return {
        "title": proof.title,
        "analysis": dict(proof.analysis or {}),
        "outcomes": [{"code": o.code, "text": o.text} for o in proof.outcomes.all()],
        "components": [{"code": c.code, "text": c.text} for c in proof.components.all()],
        "traces": [
            {
                "uuid": str(t.pk),
                "title": t.title,
                "situation": t.situation.title,
                "captured_at": t.captured_at.isoformat(),
                "body": t.body,
                "url": t.url,
                "contextualization": dict(t.context or {}),
                "files": [f.caption or f.stored_file.sha256[:12] for f in t.files.all()],
            }
            for t in proof.alive_traces()
        ],
    }


def _move(proof: Proof, user: User, kind: str, state: str, comment: str = "", **extra: Any) -> ProofEvent:
    proof.state = state
    proof.state_changed_at = timezone.now()
    proof.save(update_fields=["state", "state_changed_at", "updated_at"])
    return ProofEvent.objects.create(proof=proof, kind=kind, actor=user, comment=comment, **extra)


def _fresh(proof: Proof) -> Proof:
    """Relit la preuve verrouillée, avec ce que l'instantané lit."""
    return (
        Proof.objects.select_for_update(of=("self",))
        .prefetch_related("outcomes", "components", "links__trace__situation", "links__trace__files__stored_file")
        .get(pk=proof.pk)
    )


@transaction.atomic
def submit(proof: Proof, user: User) -> Proof:
    proof = _fresh(proof)
    if proof.portfolio.student_id != user.pk:
        raise PermissionDenied("Seul l'étudiant soumet sa preuve.")
    if not proof.is_editable:
        raise ValidationError("Cette preuve est déjà soumise ou validée.")
    if proof.status != Proof.Status.COMPLETE:
        raise ValidationError(
            "Complétez la preuve avant de la soumettre : traces contextualisées, au moins un AC et les trois réponses."
        )
    _move(proof, user, Kind.SUBMITTED, State.SUBMITTED, snapshot=snapshot(proof))
    return proof


@transaction.atomic
def withdraw(proof: Proof, user: User) -> Proof:
    proof = _fresh(proof)
    if proof.portfolio.student_id != user.pk:
        raise PermissionDenied("Seul l'étudiant retire sa soumission.")
    if proof.state != State.SUBMITTED:
        raise ValidationError("Seule une preuve soumise, pas encore examinée, peut être retirée.")
    _move(proof, user, Kind.WITHDRAWN, State.DRAFT)
    return proof


@transaction.atomic
def review(proof: Proof, user: User, decision: str, comment: str) -> Proof:
    proof = _fresh(proof)
    if not can_review(user, proof):
        raise PermissionDenied("Réservé à l'équipe (responsable ou enseignants) d'une SAÉ dont viennent les traces.")
    if proof.state != State.SUBMITTED:
        raise ValidationError("Cette preuve n'attend pas d'examen.")
    if decision == Kind.REWORK and not comment.strip():
        raise ValidationError({"comment": "Expliquez ce qu'il faut retravailler."})
    state = State.VALIDATED if decision == Kind.VALIDATED else State.REWORK
    _move(proof, user, decision, state, comment.strip())
    return proof


@transaction.atomic
def revoke(proof: Proof, user: User, comment: str) -> Proof:
    """Dévalider : la preuve validée repasse « à retravailler », avec un motif ; l'historique garde l'étape."""
    proof = _fresh(proof)
    if not can_review(user, proof):
        raise PermissionDenied("Réservé à l'équipe (responsable ou enseignants) d'une SAÉ dont viennent les traces.")
    if proof.state != State.VALIDATED:
        raise ValidationError("Seule une preuve validée peut être dévalidée.")
    if not comment.strip():
        raise ValidationError({"comment": "Expliquez pourquoi la preuve est dévalidée."})
    _move(proof, user, Kind.REVOKED, State.REWORK, comment.strip())
    return proof
