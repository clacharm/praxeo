"""Tableaux du carnet : celui de l'équipe pour ses membres, sinon le carnet personnel de l'étudiant.

La SAÉ est en groupe, le PAÉ reste individuel : seules les tâches se partagent, pas les traces ni les preuves.
"""

from __future__ import annotations

from typing import Any

from django.db.models import Max, Q

from apps.core.models import User
from apps.teams.models import Team, TeamMember

from .models import Task


def team_of(student: Any, situation: Any) -> Team | None:
    """Équipe de l'étudiant dans la situation (identifiants ou objets acceptés)."""
    return Team.objects.filter(situation=situation, memberships__student=student).first()


def board_q(student: Any, situation: Any) -> Q:
    """Tâches du tableau que voit l'étudiant dans la situation."""
    team = team_of(student, situation)
    if team is not None:
        return Q(situation=situation, team=team)
    return Q(situation=situation, owner=student, team__isnull=True)


def same_board(task: Task) -> Q:
    if task.team_id:
        return Q(situation=task.situation_id, team=task.team_id)
    return Q(situation=task.situation_id, owner=task.owner_id, team__isnull=True)


def board_members(task: Task) -> list[User]:
    """Qui peut se charger d'une tâche : les membres de l'équipe, ou l'étudiant de son carnet."""
    if task.team_id and task.team is not None:
        return list(task.team.members.all())
    return [task.owner]


def _append(tasks: list[Task], board: Q) -> None:
    """Pose les tâches en bas de leur colonne du tableau d'arrivée, dans leur ordre."""
    for status in Task.Status.values:
        column = [t for t in tasks if t.status == status]
        top = Task.objects.filter(board, status=status).exclude(pk__in=[t.pk for t in tasks]).aggregate(m=Max("order"))
        start = (top["m"] if top["m"] is not None else -1) + 1
        for rank, task in enumerate(sorted(column, key=lambda t: (t.order, t.created_at))):
            task.order = start + rank


def join(team: Team, student: User) -> None:
    """L'étudiant rejoint l'équipe : ses tâches personnelles passent dans le tableau commun, à son nom."""
    tasks = list(Task.objects.filter(situation=team.situation_id, owner=student, team__isnull=True))
    _append(tasks, Q(situation=team.situation_id, team=team))
    for task in tasks:
        task.team = team
    Task.objects.bulk_update(tasks, ["team", "order"])
    for task in tasks:
        if not task.assignees.exists():
            task.assignees.add(student)


def leave(team: Team, student: User) -> None:
    """L'étudiant quitte l'équipe : ses tâches restent à l'équipe, il ne s'en charge plus."""
    for task in Task.objects.filter(team=team, assignees=student):
        task.assignees.remove(student)


def release(team: Team) -> None:
    """L'équipe disparaît : chaque tâche revient à son auteur, dans son équipe actuelle ou son carnet personnel."""
    tasks = list(Task.objects.filter(team=team).select_related("owner"))
    by_owner: dict[int, list[Task]] = {}
    for task in tasks:
        by_owner.setdefault(task.owner_id, []).append(task)
    for owner_id, owned in by_owner.items():
        other = (
            TeamMember.objects.filter(situation=team.situation_id, student=owner_id)
            .exclude(team=team)
            .values_list("team_id", flat=True)
            .first()
        )
        board = (
            Q(situation=team.situation_id, team=other)
            if other
            else Q(situation=team.situation_id, owner=owner_id, team__isnull=True)
        )
        _append(owned, board)
        for task in owned:
            task.team_id = other
        Task.objects.bulk_update(owned, ["team", "order"])
        for task in owned:
            task.assignees.set([task.owner])
