"""PAÉ (un par étudiant et compétence) et preuves (usage d'une trace dans un PAÉ)."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models

from apps.referentials.models import Competence, EssentialComponent, LearningOutcome
from apps.traces.models import Trace

# Analyse « prouver » : pourquoi c'est de qualité, comment je m'y suis pris, ce qui montre que c'est moi.
PROVE_QUESTIONS = ("why", "how", "mine")


class Portfolio(models.Model):
    """PAÉ d'un étudiant pour une compétence, ouvert au fil des semestres."""

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="portfolios", verbose_name="étudiant"
    )
    competence = models.ForeignKey(Competence, on_delete=models.PROTECT, related_name="portfolios")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "PAÉ"
        verbose_name_plural = "PAÉ"
        constraints = [models.UniqueConstraint(fields=["student", "competence"], name="pae_portfolio_unique")]
        ordering = ["competence__number", "competence__track__code"]

    def __str__(self) -> str:
        return f"{self.student} · {self.competence}"


class Proof(models.Model):
    """Preuve : une trace, rattachée à des AC, avec une analyse « prouver » propre à cet usage."""

    class Status(models.TextChoices):
        INCOMPLETE = "incomplete", "Incomplète"
        COMPLETE = "complete", "Complète"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name="proofs", verbose_name="PAÉ")
    trace = models.ForeignKey(Trace, on_delete=models.PROTECT, related_name="proofs")
    outcomes = models.ManyToManyField(LearningOutcome, blank=True, related_name="proofs", verbose_name="AC")
    components = models.ManyToManyField(EssentialComponent, blank=True, related_name="proofs", verbose_name="CE cités")
    analysis = models.JSONField("analyse « prouver »", default=dict, blank=True)
    order = models.PositiveSmallIntegerField("ordre", default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "preuve"
        ordering = ["order", "created_at"]
        indexes = [models.Index(fields=["portfolio", "order"])]

    def __str__(self) -> str:
        return f"{self.trace} → {self.portfolio}"

    @property
    def owner_id(self) -> int:
        return self.portfolio.student_id

    @property
    def status(self) -> str:
        """Complète : trace contextualisée, analyse rédigée, au moins un AC (``outcomes`` préchargés de préférence)."""
        answered = all((self.analysis or {}).get(q, "").strip() for q in PROVE_QUESTIONS)
        complete = self.trace.context_status == Trace.ContextStatus.DONE and answered and len(self.outcomes.all()) > 0
        return self.Status.COMPLETE if complete else self.Status.INCOMPLETE
