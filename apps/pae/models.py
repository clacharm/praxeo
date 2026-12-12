"""PAÉ (un par étudiant et compétence) et preuves (une ou plusieurs traces mises en valeur dans un PAÉ)."""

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
    """Preuve : une ou plusieurs traces, possiblement de plusieurs SAÉ, rattachées à des AC,
    avec une analyse « prouver » propre à cet usage."""

    class Status(models.TextChoices):
        INCOMPLETE = "incomplete", "Incomplète"
        COMPLETE = "complete", "Complète"

    class State(models.TextChoices):
        """Circuit : l'étudiant soumet, un enseignant d'une SAÉ de ses traces valide ou renvoie."""

        DRAFT = "draft", "Brouillon"
        SUBMITTED = "submitted", "Soumise"
        VALIDATED = "validated", "Validée"
        REWORK = "rework", "À retravailler"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name="proofs", verbose_name="PAÉ")
    title = models.CharField("titre", max_length=200)
    state = models.CharField("état", max_length=10, choices=State.choices, default=State.DRAFT)
    state_changed_at = models.DateTimeField("état changé le", null=True, blank=True)
    traces = models.ManyToManyField(Trace, through="ProofTrace", related_name="proofs")
    outcomes = models.ManyToManyField(LearningOutcome, blank=True, related_name="proofs", verbose_name="AC")
    components = models.ManyToManyField(EssentialComponent, blank=True, related_name="proofs", verbose_name="CE cités")
    analysis = models.JSONField("analyse « prouver »", default=dict, blank=True)
    order = models.PositiveSmallIntegerField("ordre", default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "preuve"
        ordering = ["order", "created_at"]
        indexes = [models.Index(fields=["portfolio", "order"]), models.Index(fields=["state", "state_changed_at"])]

    def __str__(self) -> str:
        return f"{self.title} → {self.portfolio}"

    @property
    def is_editable(self) -> bool:
        """L'étudiant modifie un brouillon ou une preuve à retravailler ; pas pendant l'examen, ni après validation."""
        return self.state in (self.State.DRAFT, self.State.REWORK)

    @property
    def owner_id(self) -> int:
        return self.portfolio.student_id

    def alive_traces(self) -> list[Trace]:
        """Traces non supprimées, dans l'ordre de la preuve (``links__trace`` préchargés de préférence)."""
        return [link.trace for link in self.links.all() if link.trace.deleted_at is None]

    @property
    def status(self) -> str:
        """Complète : traces toutes contextualisées, analyse rédigée, au moins un AC (relations préchargées de préférence)."""
        answered = all((self.analysis or {}).get(q, "").strip() for q in PROVE_QUESTIONS)
        traces = self.alive_traces()
        contextualized = bool(traces) and all(t.context_status == Trace.ContextStatus.DONE for t in traces)
        complete = contextualized and answered and len(self.outcomes.all()) > 0
        return self.Status.COMPLETE if complete else self.Status.INCOMPLETE


class ProofTrace(models.Model):
    """Trace d'une preuve, à sa place dans la preuve. La trace n'est pas copiée."""

    proof = models.ForeignKey(Proof, on_delete=models.CASCADE, related_name="links")
    trace = models.ForeignKey(Trace, on_delete=models.PROTECT, related_name="proof_links")
    order = models.PositiveSmallIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "trace d'une preuve"
        verbose_name_plural = "traces d'une preuve"
        ordering = ["order", "pk"]
        constraints = [models.UniqueConstraint(fields=["proof", "trace"], name="pae_proof_trace_unique")]

    def __str__(self) -> str:
        return f"{self.trace} ∈ {self.proof}"


class ProofEvent(models.Model):
    """Événement du circuit d'une preuve. Ajout seul : l'historique n'est jamais réécrit.
    Une soumission fige un instantané de la preuve et de ses traces."""

    class Kind(models.TextChoices):
        SUBMITTED = "submitted", "Soumise"
        WITHDRAWN = "withdrawn", "Soumission retirée"
        VALIDATED = "validated", "Validée"
        REWORK = "rework", "À retravailler"
        REVOKED = "revoked", "Dévalidée"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    proof = models.ForeignKey(Proof, on_delete=models.CASCADE, related_name="events", verbose_name="preuve")
    kind = models.CharField("événement", max_length=10, choices=Kind.choices)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", verbose_name="par")
    comment = models.TextField("commentaire", blank=True)
    snapshot = models.JSONField("instantané", default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "événement d'une preuve"
        verbose_name_plural = "événements des preuves"
        ordering = ["created_at", "pk"]

    def __str__(self) -> str:
        return f"{self.proof} : {self.get_kind_display()}"


# Ce qu'un enseignant peut décider sur une preuve soumise.
PROOF_REVIEW_DECISIONS = [(k.value, k.label) for k in (ProofEvent.Kind.VALIDATED, ProofEvent.Kind.REWORK)]


class Level(models.TextChoices):
    """Évaluation par l'équipe (AC et critères)."""

    NACQ = "nacq", "Non acquis"
    IN_PROGRESS = "in_progress", "En cours d'acquisition"
    ACQUIRED = "acquired", "Acquis"
    EXCEEDED = "exceeded", "Dépassé"


VALIDATED_LEVELS = (Level.ACQUIRED, Level.EXCEEDED)
# Nombre d'axes exigé par niveau (min, max), réglable par département : settings["axes_by_level"].
DEFAULT_AXES_BY_LEVEL: dict[str, tuple[int, int]] = {
    Level.NACQ: (2, 3),
    Level.IN_PROGRESS: (2, 2),
    Level.ACQUIRED: (1, 1),
    Level.EXCEEDED: (0, 0),
}


class Assessment(models.Model):
    """Évaluation d'un étudiant, souvent à l'oral d'une SAÉ. Commune à ses co-évaluateurs ; définitive une fois publiée."""

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assessments", verbose_name="étudiant"
    )
    situation = models.ForeignKey(
        "situations.Situation", on_delete=models.PROTECT, null=True, blank=True, related_name="assessments"
    )
    assessors = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="assessments_given", verbose_name="évaluateurs"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", verbose_name="créée par"
    )
    grid_version = models.ForeignKey(
        "grids.GridVersion",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assessments",
        verbose_name="version de grille",
        help_text="Version de la grille avec laquelle l'évaluation a été commencée ; elle ne change plus.",
    )
    comment = models.TextField("commentaire général", blank=True)
    published_at = models.DateTimeField("publiée le", null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "évaluation"
        ordering = ["-published_at", "-created_at"]
        indexes = [models.Index(fields=["student", "published_at"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(published_at__isnull=True) | models.Q(published_by__isnull=False),
                name="pae_assessment_published_by",
            )
        ]

    def __str__(self) -> str:
        where = f" · {self.situation}" if self.situation_id else ""
        return f"{self.student}{where}"

    @property
    def is_published(self) -> bool:
        return self.published_at is not None


class RegressionDecision(models.TextChoices):
    """Décision du responsable de la compétence sur une régression publiée."""

    PENDING = "pending", "En attente"
    UPHELD = "upheld", "Maintenue"
    OVERRULED = "overruled", "Annulée"


# Ce que le responsable de la compétence peut décider (une régression en attente ne se « décide » pas).
REGRESSION_VERDICTS = [(c.value, c.label) for c in (RegressionDecision.UPHELD, RegressionDecision.OVERRULED)]


class OutcomeAssessment(models.Model):
    """Niveau atteint sur un AC dans une évaluation."""

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="outcome_lines")
    outcome = models.ForeignKey(
        LearningOutcome, on_delete=models.PROTECT, related_name="assessments", verbose_name="AC"
    )
    level = models.CharField("niveau", max_length=12, choices=Level.choices)
    comment = models.TextField("commentaire", blank=True)
    proofs = models.ManyToManyField(Proof, blank=True, related_name="assessments", verbose_name="preuves")
    regression = models.BooleanField("régression confirmée", default=False)
    # Régression : niveau validé qu'elle remplace, puis décision du responsable de la compétence.
    regression_from = models.CharField("niveau précédent", max_length=12, choices=Level.choices, blank=True)
    regression_decision = models.CharField(
        "décision sur la régression", max_length=10, choices=RegressionDecision.choices, blank=True
    )
    regression_note = models.TextField("motif de la décision", blank=True)
    regression_decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="décidée par",
    )
    regression_decided_at = models.DateTimeField("décidée le", null=True, blank=True)
    observations = models.JSONField(
        "critères observables",
        default=list,
        blank=True,
        help_text="Observables de l'AC dans la grille de l'évaluation : [{key, level | observed | value}]. "
        "Ils éclairent le niveau, sans jamais le calculer.",
    )

    class Meta:
        verbose_name = "évaluation d'AC"
        verbose_name_plural = "évaluations d'AC"
        constraints = [models.UniqueConstraint(fields=["assessment", "outcome"], name="pae_outcome_line_unique")]
        ordering = ["outcome__level__number", "outcome__order", "outcome__code"]

    def __str__(self) -> str:
        return f"{self.outcome} : {self.get_level_display()}"


class CriterionAssessment(models.Model):
    """Critère de la grille de l'évaluation, évalué en formatif, selon son mode : un niveau, observé ou non, ou une
    valeur sur le curseur."""

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="criteria")
    criterion = models.CharField("critère", max_length=40, help_text="Clé du critère dans la version de grille.")
    level = models.CharField("niveau", max_length=12, choices=Level.choices, blank=True)
    observed = models.BooleanField("observé", null=True, blank=True)
    value = models.SmallIntegerField("valeur", null=True, blank=True)
    comment = models.TextField("commentaire", blank=True)

    class Meta:
        verbose_name = "évaluation de critère"
        verbose_name_plural = "évaluations de critères"
        constraints = [models.UniqueConstraint(fields=["assessment", "criterion"], name="pae_criterion_unique")]

    def __str__(self) -> str:
        if self.level:
            return f"{self.criterion} : {self.get_level_display()}"
        if self.observed is not None:
            return f"{self.criterion} : {'observé' if self.observed else 'non observé'}"
        return f"{self.criterion} : {self.value}"


class ImprovementAxis(models.Model):
    """Axe d'amélioration, rattaché à un ou plusieurs AC de l'évaluation."""

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="axes")
    text = models.TextField("axe")
    outcomes = models.ManyToManyField(LearningOutcome, related_name="axes", verbose_name="AC")
    order = models.PositiveSmallIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "axe d'amélioration"
        verbose_name_plural = "axes d'amélioration"
        ordering = ["order", "pk"]

    def __str__(self) -> str:
        return self.text[:60]


class Positioning(models.Model):
    """Positionnement de l'étudiant sur un AC, global ou dans une situation. Ajout seul : la dernière ligne fait foi."""

    class Value(models.TextChoices):
        NOT_ADDRESSED = "not_addressed", "Non abordé"
        IN_PROGRESS = "in_progress", "En cours d'acquisition"
        ACQUIRED = "acquired", "Acquis"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="positionings", verbose_name="étudiant"
    )
    outcome = models.ForeignKey(
        LearningOutcome, on_delete=models.PROTECT, related_name="positionings", verbose_name="AC"
    )
    situation = models.ForeignKey(
        "situations.Situation", on_delete=models.PROTECT, null=True, blank=True, related_name="positionings"
    )
    value = models.CharField("positionnement", max_length=16, choices=Value.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "positionnement"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["student", "outcome", "created_at"])]

    def __str__(self) -> str:
        return f"{self.student} · {self.outcome} : {self.get_value_display()}"

    @property
    def owner_id(self) -> int:
        return self.student_id
