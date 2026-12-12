"""Équipes projet : les étudiants qui font une SAÉ ensemble. La SAÉ est en groupe, le PAÉ reste individuel."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class Team(models.Model):
    """Équipe d'une situation institutionnelle, formée par ses étudiants ; l'équipe de la SAÉ peut la corriger."""

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    situation = models.ForeignKey("situations.Situation", on_delete=models.CASCADE, related_name="teams")
    name = models.CharField("nom", max_length=80)
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="TeamMember",
        through_fields=("team", "student"),
        related_name="teams",
        verbose_name="membres",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "équipe"
        ordering = ["name", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["situation", "name"],
                name="teams_name_unique_per_situation",
                violation_error_message="Une équipe de cette situation porte déjà ce nom.",
            )
        ]

    def __str__(self) -> str:
        return self.name


class TeamMember(models.Model):
    """Appartenance à une équipe : un étudiant n'est que dans une équipe par situation."""

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships")
    # Recopiée de l'équipe pour la contrainte « une équipe par situation ».
    situation = models.ForeignKey("situations.Situation", on_delete=models.CASCADE, related_name="+")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_memberships")
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "membre d'équipe"
        constraints = [
            models.UniqueConstraint(
                fields=["situation", "student"],
                name="teams_one_team_per_situation",
                violation_error_message="Cet étudiant est déjà dans une équipe de cette situation.",
            )
        ]

    def __str__(self) -> str:
        return f"{self.student} · {self.team}"
