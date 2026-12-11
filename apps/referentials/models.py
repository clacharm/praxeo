"""Référentiel de compétences d'un programme national (PN) de BUT."""

from __future__ import annotations

import uuid

from django.db import models


class Source(models.TextChoices):
    PN2027 = "pn2027", "PN 2027"
    PN2022 = "pn2022", "Repris du PN 2022 (à vérifier)"
    INFERRED = "inferred", "Déduit (à vérifier)"
    MISSING = "missing", "Absent des sources (à compléter)"
    LOCAL = "local", "Ajout local"


class Programme(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Pré-version"
        OFFICIAL = "official", "Officiel"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=20)
    name = models.CharField("intitulé", max_length=200)
    version = models.CharField(max_length=50)  # « PN 2027 »
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.DRAFT)
    notice = models.TextField("avertissement", blank=True)

    class Meta:
        verbose_name = "programme national"
        verbose_name_plural = "programmes nationaux"
        constraints = [models.UniqueConstraint(fields=["code", "version"], name="referentials_programme_unique")]
        ordering = ["code", "version"]

    def __str__(self) -> str:
        return f"{self.code} · {self.version}"


class Track(models.Model):
    """Parcours (ESE, EGE, ARI…)."""

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    programme = models.ForeignKey(Programme, on_delete=models.CASCADE, related_name="tracks")
    code = models.CharField(max_length=20)
    name = models.CharField("intitulé", max_length=200)
    source = models.CharField("provenance", max_length=10, choices=Source.choices, default=Source.PN2027)

    class Meta:
        verbose_name = "parcours"
        verbose_name_plural = "parcours"
        constraints = [models.UniqueConstraint(fields=["programme", "code"], name="referentials_track_unique")]
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class Competence(models.Model):
    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    programme = models.ForeignKey(Programme, on_delete=models.CASCADE, related_name="competences")
    number = models.PositiveSmallIntegerField("numéro")
    # Compétence de parcours : propre à un parcours. Sinon commune à tous.
    track = models.ForeignKey(Track, on_delete=models.CASCADE, null=True, blank=True, related_name="competences")
    short_name = models.CharField("nom court", max_length=50)
    name = models.CharField("intitulé", max_length=255)
    source = models.CharField("provenance", max_length=10, choices=Source.choices, default=Source.PN2027)

    class Meta:
        verbose_name = "compétence"
        constraints = [
            models.UniqueConstraint(
                fields=["programme", "number", "track"], name="referentials_competence_unique", nulls_distinct=False
            )
        ]
        ordering = ["number", "track__code"]

    def __str__(self) -> str:
        return self.short_name


class EssentialComponent(models.Model):
    """Composante essentielle (CE) : critère de qualité de la compétence, quel que soit le niveau."""

    competence = models.ForeignKey(Competence, on_delete=models.CASCADE, related_name="components")
    code = models.CharField(max_length=20)
    text = models.TextField("texte")
    source = models.CharField("provenance", max_length=10, choices=Source.choices, default=Source.PN2027)

    class Meta:
        verbose_name = "composante essentielle"
        verbose_name_plural = "composantes essentielles"
        constraints = [models.UniqueConstraint(fields=["competence", "code"], name="referentials_component_unique")]
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class Level(models.Model):
    """Niveau de développement d'une compétence ; son numéro est l'année de BUT."""

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    competence = models.ForeignKey(Competence, on_delete=models.CASCADE, related_name="levels")
    number = models.PositiveSmallIntegerField("niveau")
    name = models.CharField("intitulé", max_length=255, blank=True)
    source = models.CharField("provenance de l'intitulé", max_length=10, choices=Source.choices, default=Source.PN2027)

    class Meta:
        verbose_name = "niveau"
        constraints = [models.UniqueConstraint(fields=["competence", "number"], name="referentials_level_unique")]
        ordering = ["number"]

    def __str__(self) -> str:
        return f"{self.competence} · niveau {self.number}"


class LearningOutcome(models.Model):
    """Apprentissage critique (AC)."""

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    level = models.ForeignKey(Level, on_delete=models.CASCADE, related_name="outcomes")
    code = models.CharField(max_length=20)
    text = models.TextField("texte")
    order = models.PositiveSmallIntegerField(default=0)
    source = models.CharField("provenance", max_length=10, choices=Source.choices, default=Source.PN2027)

    class Meta:
        verbose_name = "apprentissage critique"
        verbose_name_plural = "apprentissages critiques"
        constraints = [models.UniqueConstraint(fields=["level", "code"], name="referentials_outcome_unique")]
        ordering = ["order", "code"]

    def __str__(self) -> str:
        return self.code


class ProfessionalSituation(models.Model):
    """Situation professionnelle (famille de situations) dans laquelle la compétence s'exerce."""

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    competence = models.ForeignKey(Competence, on_delete=models.CASCADE, related_name="professional_situations")
    code = models.CharField(max_length=20)
    text = models.TextField("texte")
    order = models.PositiveSmallIntegerField(default=0)
    source = models.CharField("provenance", max_length=10, choices=Source.choices, default=Source.PN2027)

    class Meta:
        verbose_name = "situation professionnelle"
        verbose_name_plural = "situations professionnelles"
        constraints = [
            models.UniqueConstraint(fields=["competence", "code"], name="referentials_professional_situation_unique")
        ]
        ordering = ["order", "code"]

    def __str__(self) -> str:
        return self.code
