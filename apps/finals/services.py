"""PAÉ final : documents des étudiants, remise figée, déblocage individuel."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.core.models import User
from apps.organization.models import Enrollment
from apps.pae.services import open_competences

from .models import FinalEvent, FinalPart, FinalPortfolio, FinalRequest


def enrollment_for(request: FinalRequest, student: User) -> Enrollment | None:
    return (
        Enrollment.objects.filter(student=student, semester=request.semester_id, status=Enrollment.Status.ACTIVE)
        .select_related("semester__programme")
        .first()
    )


def requested_for(request: FinalRequest, enrollment: Enrollment) -> list[Any]:
    """Compétences demandées que l'étudiant a ouvertes (selon son parcours), dans l'ordre du référentiel."""
    opened = set(open_competences(enrollment).values_list("pk", flat=True))
    return [c for c in request.competences.order_by("number") if c.pk in opened]


def ensure_final(request: FinalRequest, student: User) -> FinalPortfolio | None:
    """Le PAÉ final de l'étudiant pour la demande, créé à la première consultation avec ses parties."""
    final = FinalPortfolio.objects.filter(request=request, student=student).first()
    if final is not None:
        return final
    enrollment = enrollment_for(request, student)
    competences = requested_for(request, enrollment) if enrollment else []
    if not competences:
        return None
    with transaction.atomic():
        final, created = FinalPortfolio.objects.get_or_create(request=request, student=student)
        if created:  # pragma: no branch - deux premières consultations simultanées
            FinalPart.objects.bulk_create(
                FinalPart(final=final, competence=c, order=rank) for rank, c in enumerate(competences)
            )
    return final


def requests_for(student: User) -> QuerySet[FinalRequest]:
    semesters = Enrollment.objects.filter(student=student, status=Enrollment.Status.ACTIVE).values("semester")
    return FinalRequest.objects.filter(semester__in=semesters)


def ensure_finals(student: User) -> None:
    for request in requests_for(student):
        ensure_final(request, student)


def check_open(final: FinalPortfolio) -> None:
    if final.state == FinalPortfolio.State.SUBMITTED:
        raise ValidationError("Votre PAÉ final est remis : il ne se modifie plus, sauf déblocage.")
    if not final.is_open:
        raise ValidationError(
            "L'échéance est passée : demandez à votre référent PAÉ de débloquer votre PAÉ final pour le terminer."
        )


def snapshot(final: FinalPortfolio) -> dict[str, Any]:
    return {
        "parts": [
            {"competence": p.competence.short_name, "number": p.competence.number, "text": p.text}
            for p in final.parts.select_related("competence")
        ]
    }


@transaction.atomic
def submit(final: FinalPortfolio, by: User) -> FinalPortfolio:
    check_open(final)
    if not any(p.text.strip() for p in final.parts.all()):
        raise ValidationError("Rédigez au moins une partie avant de remettre votre PAÉ final.")
    final.state = FinalPortfolio.State.SUBMITTED
    final.submitted_at = timezone.now()
    final.save(update_fields=["state", "submitted_at", "updated_at"])
    FinalEvent.objects.create(final=final, kind=FinalEvent.Kind.SUBMITTED, author=by, snapshot=snapshot(final))
    return final


@transaction.atomic
def unlock(final: FinalPortfolio, until: datetime, by: User, comment: str = "") -> FinalPortfolio:
    """Donne à l'étudiant sa propre échéance ; un PAÉ final remis redevient modifiable."""
    if until <= timezone.now():
        raise ValidationError({"until": ["Choisissez une date à venir."]})
    final.extended_until = until
    final.state = FinalPortfolio.State.DRAFT
    final.save(update_fields=["extended_until", "state", "updated_at"])
    FinalEvent.objects.create(final=final, kind=FinalEvent.Kind.UNLOCKED, author=by, until=until, comment=comment)
    return final


def save_part(final: FinalPortfolio, competence: Any, text: str) -> FinalPart:
    check_open(final)
    part = final.parts.filter(competence=competence).first()
    if part is None:
        raise ValidationError({"competence": ["Cette compétence n'est pas demandée dans votre PAÉ final."]})
    part.text = text
    part.save(update_fields=["text", "updated_at"])
    return part
