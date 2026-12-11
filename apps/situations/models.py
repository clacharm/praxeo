"""Situations : portes d'entrée de toute trace (SAÉ, projet, jeu sérieux, situation personnelle…)."""

from __future__ import annotations

import uuid

from django.db import models
from django.db.models import F, Q

from apps.core.models import Department, User
from apps.organization.models import Group, Semester
from apps.referentials.models import LearningOutcome, ProfessionalSituation


class Situation(models.Model):
    class Kind(models.TextChoices):
        SAE = "sae", "SAÉ"
        PROJECT = "project", "Projet"
        SERIOUS_GAME = "serious_game", "Jeu sérieux"
        INTERNSHIP = "internship", "Stage"
        APPRENTICESHIP = "apprenticeship", "Alternance"
        SESSION = "session", "Séance"
        PRACTICE_ANALYSIS = "practice_analysis", "Analyse de pratique"
        PERSONAL = "personal", "Situation personnelle"

    class Origin(models.TextChoices):
        INSTITUTIONAL = "institutional", "Institutionnelle"
        PERSONAL = "personal", "Personnelle"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="situations")
    kind = models.CharField("type", max_length=20, choices=Kind.choices)
    origin = models.CharField("origine", max_length=15, choices=Origin.choices)
    # Étudiant propriétaire d'une situation personnelle ; vide pour une situation institutionnelle.
    owner = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name="situations", verbose_name="étudiant"
    )
    semester = models.ForeignKey(
        Semester, on_delete=models.PROTECT, null=True, blank=True, related_name="situations", verbose_name="semestre"
    )
    title = models.CharField("titre", max_length=200)
    description = models.TextField("description", blank=True)
    starts_on = models.DateField("début", null=True, blank=True)
    ends_on = models.DateField("fin", null=True, blank=True)
    targeted_outcomes = models.ManyToManyField(
        LearningOutcome, blank=True, related_name="situations", verbose_name="AC visés"
    )
    professional_situations = models.ManyToManyField(
        ProfessionalSituation, blank=True, related_name="situations", verbose_name="situations professionnelles"
    )
    # Public d'une situation institutionnelle : sans groupe ni étudiant choisi, tout le semestre.
    audience_groups = models.ManyToManyField(
        Group, blank=True, related_name="situations", verbose_name="groupes du public"
    )
    audience_students = models.ManyToManyField(
        User, blank=True, related_name="audience_situations", verbose_name="étudiants du public"
    )
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="créée par"
    )
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "situation"
        ordering = ["-starts_on", "title"]
        constraints = [
            models.CheckConstraint(
                condition=(Q(kind="personal") & Q(origin="personal"))
                | (~Q(kind="personal") & Q(origin="institutional")),
                name="situations_origin_matches_kind",
                violation_error_message="Seule une situation personnelle a l'origine « personnelle ».",
            ),
            models.CheckConstraint(
                condition=(Q(origin="personal") & Q(owner__isnull=False) & Q(semester__isnull=True))
                | (Q(origin="institutional") & Q(owner__isnull=True) & Q(semester__isnull=False)),
                name="situations_owner_or_semester",
                violation_error_message=(
                    "Une situation personnelle a un étudiant et pas de semestre ; "
                    "une situation institutionnelle a un semestre et pas d'étudiant."
                ),
            ),
            models.CheckConstraint(
                condition=Q(starts_on__isnull=True) | Q(ends_on__isnull=True) | Q(ends_on__gte=F("starts_on")),
                name="situations_dates_ordered",
                violation_error_message="La fin précède le début.",
            ),
        ]
        indexes = [models.Index(fields=["department", "origin"]), models.Index(fields=["semester", "kind"])]

    def __str__(self) -> str:
        return self.title

    @property
    def is_personal(self) -> bool:
        return self.origin == self.Origin.PERSONAL
