"""Planning initial du carnet (figé une fois par tableau : l'étudiant ou son équipe) et ordre des cartes."""

from __future__ import annotations

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.core.models import User
from apps.situations.models import Situation

from .boards import board_q, same_board, team_of
from .models import Task


@transaction.atomic
def freeze_plan(user: User, situation: Situation) -> int:
    """Recopie le prévu de chaque tâche de l'étudiant dans la situation ; renvoie le nombre de tâches figées.

    Les tâches ajoutées ensuite n'ont pas de planning initial : on voit ce qui est venu en cours de route.
    """
    tasks = Task.objects.select_for_update().filter(board_q(user, situation))
    frozen = tasks.filter(baseline_frozen_at__isnull=False).order_by("baseline_frozen_at").first()
    if frozen is not None and frozen.baseline_frozen_at is not None:
        day = timezone.localtime(frozen.baseline_frozen_at).strftime("%d/%m/%Y")
        whose = "Le planning initial de l'équipe" if team_of(user, situation) else "Votre planning initial"
        raise ValidationError(f"{whose} est déjà figé, depuis le {day}.")
    if not tasks.filter(Q(planned_start__isnull=False) | Q(planned_end__isnull=False)).exists():
        raise ValidationError("Planifiez au moins une tâche (début ou fin prévus) avant de figer votre planning.")
    return tasks.update(
        baseline_start=F("planned_start"), baseline_end=F("planned_end"), baseline_frozen_at=timezone.now()
    )


@transaction.atomic
def place(task: Task, position: int) -> list[Task]:
    """Pose la tâche au rang ``position`` de sa colonne (bornée), renumérote la colonne et la renvoie dans l'ordre."""
    others = (
        Task.objects.select_for_update()
        .filter(same_board(task), status=task.status)
        .exclude(pk=task.pk)
        .order_by("order", "created_at")
    )
    column = list(others)
    column.insert(max(0, min(position, len(column))), task)
    for rank, item in enumerate(column):
        item.order = rank
    Task.objects.bulk_update(column, ["order"])
    return column
