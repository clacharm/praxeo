"""Composer une équipe : membres du public de la SAÉ, une seule équipe par étudiant et par SAÉ."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from django.db import transaction
from django.db.models import QuerySet
from rest_framework.exceptions import ValidationError

from apps.core.models import User
from apps.logbook import boards
from apps.situations.audience import situation_students
from apps.situations.models import Situation

from .models import Team, TeamMember


def without_team(situation: Situation) -> QuerySet[Any]:
    """Étudiants du public de la situation qui ne sont dans aucune de ses équipes."""
    taken = TeamMember.objects.filter(situation=situation).values("student")
    return situation_students(situation).exclude(pk__in=taken).order_by("last_name", "first_name")


def check_candidates(situation: Situation, students: Iterable[User]) -> None:
    """Chaque étudiant doit être du public de la situation et n'être dans aucune de ses équipes."""
    audience = set(situation_students(situation).values_list("pk", flat=True))
    errors = []
    for student in students:
        if student.pk not in audience:
            errors.append(f"{student.first_name} {student.last_name} ne fait pas partie du public de la situation.")
            continue
        membership = TeamMember.objects.filter(situation=situation, student=student).select_related("team").first()
        if membership is not None:
            errors.append(
                f"{student.first_name} {student.last_name} est déjà dans l'équipe « {membership.team.name} »."
            )
    if errors:
        raise ValidationError({"members": errors})


def add_members(team: Team, students: Iterable[User], by: User) -> None:
    students = list(students)
    check_candidates(team.situation, students)
    TeamMember.objects.bulk_create(
        TeamMember(team=team, situation_id=team.situation_id, student=s, added_by=by) for s in students
    )
    for student in students:
        boards.join(team, student)  # ses cartes personnelles passent dans le tableau commun


@transaction.atomic
def remove_member(team: Team, student: User) -> bool:
    """Retire l'étudiant ; une équipe vide disparaît. Renvoie vrai si l'équipe existe encore."""
    deleted, _ = team.memberships.filter(student=student).delete()
    if not deleted:
        raise ValidationError({"student": ["Cet étudiant n'est pas dans l'équipe."]})
    boards.leave(team, student)
    if not team.memberships.exists():
        dissolve(team)
        return False
    return True


@transaction.atomic
def dissolve(team: Team) -> None:
    """Supprime l'équipe ; ses tâches reviennent à leurs auteurs."""
    boards.release(team)
    team.delete()
