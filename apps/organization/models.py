"""Organisation pédagogique : années, semestres, groupes et inscriptions des étudiants."""

from __future__ import annotations

import uuid

from django.db import models

from apps.core.models import Department, User
from apps.referentials.models import Programme, Track


class AcademicYear(models.Model):
    label = models.CharField("année universitaire", max_length=9, unique=True)  # « 2026-2027 »
    start = models.DateField("début")
    end = models.DateField("fin")

    class Meta:
        verbose_name = "année universitaire"
        verbose_name_plural = "années universitaires"
        ordering = ["-start"]

    def __str__(self) -> str:
        return self.label


class Semester(models.Model):
    """Semestre d'une promotion. Le référentiel est rattaché à la promotion."""

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="semesters")
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name="semesters")
    number = models.PositiveSmallIntegerField("numéro")
    programme = models.ForeignKey(Programme, on_delete=models.PROTECT, verbose_name="référentiel")

    class Meta:
        verbose_name = "semestre"
        constraints = [
            models.UniqueConstraint(
                fields=["department", "academic_year", "number"], name="organization_semester_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(number__gte=1, number__lte=6), name="organization_semester_number_range"
            ),
        ]
        ordering = ["department__code", "-academic_year__start", "number"]

    def __str__(self) -> str:
        return f"{self.department} S{self.number} {self.academic_year}"


class Group(models.Model):
    class Kind(models.TextChoices):
        TD = "td", "TD"
        TP = "tp", "TP"
        OTHER = "other", "Autre"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    semester = models.ForeignKey(Semester, on_delete=models.CASCADE, related_name="groups")
    kind = models.CharField("type", max_length=5, choices=Kind.choices, default=Kind.OTHER)
    name = models.CharField("nom", max_length=50)

    class Meta:
        verbose_name = "groupe"
        constraints = [models.UniqueConstraint(fields=["semester", "name"], name="organization_group_unique")]
        ordering = ["kind", "name"]

    def __str__(self) -> str:
        return f"{self.name} · {self.semester}"

    @classmethod
    def kind_from_name(cls, name: str) -> str:
        prefix = name[:2].upper()
        return {"TD": cls.Kind.TD, "TP": cls.Kind.TP}.get(prefix, cls.Kind.OTHER)


class Enrollment(models.Model):
    """Inscription d'un étudiant à un semestre. Un étudiant désinscrit est archivé, jamais supprimé."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Inscrit"
        ARCHIVED = "archived", "Archivé"

    class Origin(models.TextChoices):
        CSV = "csv", "Import CSV"
        SCODOC = "scodoc", "ScoDoc"
        MANUAL = "manual", "Saisie manuelle"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(User, on_delete=models.PROTECT, related_name="enrollments", verbose_name="étudiant")
    semester = models.ForeignKey(Semester, on_delete=models.PROTECT, related_name="enrollments")
    track = models.ForeignKey(Track, on_delete=models.PROTECT, null=True, blank=True, verbose_name="parcours")
    groups = models.ManyToManyField(Group, blank=True, related_name="enrollments", verbose_name="groupes")
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.ACTIVE)
    source = models.CharField("origine", max_length=10, choices=Origin.choices, default=Origin.MANUAL)
    updated_at = models.DateTimeField("mise à jour", auto_now=True)

    class Meta:
        verbose_name = "inscription"
        constraints = [models.UniqueConstraint(fields=["student", "semester"], name="organization_enrollment_unique")]
        ordering = ["student__last_name", "student__first_name"]

    def __str__(self) -> str:
        return f"{self.student.get_full_name()} · {self.semester}"


class FollowedGroup(models.Model):
    """Groupe de TD ou de TP qu'un enseignant suit, coché par lui-même. Ne donne aucun droit : sert de filtre par défaut."""

    teacher = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="followed_groups", verbose_name="enseignant"
    )
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="followers", verbose_name="groupe")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "groupe suivi"
        verbose_name_plural = "groupes suivis"
        constraints = [models.UniqueConstraint(fields=["teacher", "group"], name="organization_followedgroup_unique")]

    def __str__(self) -> str:
        return f"{self.teacher.get_full_name()} suit {self.group}"
