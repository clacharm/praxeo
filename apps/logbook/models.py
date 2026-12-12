"""Carnet de suivi d'une situation : les tâches de l'étudiant, en Kanban et en Gantt."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class Task(models.Model):
    """Tâche que l'étudiant (ou son équipe) se donne dans une situation : son prévu, puis son réel (Gantt)."""

    class Status(models.TextChoices):
        TODO = "todo", "À faire"
        DOING = "doing", "En cours"
        DONE = "done", "Fait"
        ABANDONED = "abandoned", "Piste abandonnée"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    situation = models.ForeignKey("situations.Situation", on_delete=models.CASCADE, related_name="tasks")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tasks", verbose_name="étudiant"
    )
    # Tableau d'équipe : la tâche appartient à l'équipe, chaque membre la modifie ; sans équipe, carnet personnel.
    team = models.ForeignKey(
        "teams.Team", on_delete=models.SET_NULL, null=True, blank=True, related_name="tasks", verbose_name="équipe"
    )
    assignees = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="assigned_tasks", verbose_name="qui s'en charge"
    )
    title = models.CharField("titre", max_length=200)
    notes = models.TextField("notes", blank=True, max_length=5000)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.TODO)
    order = models.PositiveIntegerField("ordre dans la colonne", default=0)
    planned_start = models.DateField("début prévu", null=True, blank=True)
    planned_end = models.DateField("fin prévue", null=True, blank=True)
    # Dates réelles : posées au changement de colonne, corrigées puis validées par l'étudiant.
    started_on = models.DateField("début réel", null=True, blank=True)
    done_on = models.DateField("fin réelle", null=True, blank=True, help_text="Faite ou abandonnée le.")
    # Planning initial : le prévu recopié quand l'étudiant le fige ; les glissements se mesurent par rapport à lui.
    baseline_start = models.DateField("début du planning initial", null=True, blank=True)
    baseline_end = models.DateField("fin du planning initial", null=True, blank=True)
    baseline_frozen_at = models.DateTimeField(
        "planning initial figé le", null=True, blank=True, help_text="Vide : tâche ajoutée après le planning initial."
    )
    traces = models.ManyToManyField("traces.Trace", blank=True, related_name="tasks", verbose_name="traces")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "tâche"
        ordering = ["order", "created_at"]
        indexes = [models.Index(fields=["situation", "owner"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(planned_start__isnull=True)
                | models.Q(planned_end__isnull=True)
                | models.Q(planned_end__gte=models.F("planned_start")),
                name="logbook_task_plan_ordered",
                violation_error_message="La fin prévue ne peut pas précéder le début prévu.",
            ),
            models.CheckConstraint(
                condition=models.Q(started_on__isnull=True)
                | models.Q(done_on__isnull=True)
                | models.Q(done_on__gte=models.F("started_on")),
                name="logbook_task_real_ordered",
                violation_error_message="La fin réelle ne peut pas précéder le début réel.",
            ),
        ]

    def __str__(self) -> str:
        return self.title
