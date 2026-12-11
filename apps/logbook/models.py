"""Carnet de suivi d'une situation : les tâches de l'étudiant, en Kanban aujourd'hui, en Gantt demain."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class Task(models.Model):
    """Tâche que l'étudiant se donne dans une situation. Les dates prévues serviront au Gantt."""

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
    title = models.CharField("titre", max_length=200)
    notes = models.TextField("notes", blank=True, max_length=5000)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.TODO)
    order = models.PositiveIntegerField("ordre dans la colonne", default=0)
    planned_start = models.DateField("début prévu", null=True, blank=True)
    planned_end = models.DateField("fin prévue", null=True, blank=True)
    done_on = models.DateField("faite le", null=True, blank=True)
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
            )
        ]

    def __str__(self) -> str:
        return self.title
