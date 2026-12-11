"""Fichiers stockés une seule fois, sous leur empreinte SHA-256, et traces des étudiants."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class StoredFile(models.Model):
    """Contenu normalisé (images sans métadonnées), partagé par toutes ses utilisations."""

    sha256 = models.CharField(primary_key=True, max_length=64)
    size = models.PositiveBigIntegerField("taille (octets)")
    mime = models.CharField("type", max_length=100)
    storage_key = models.CharField(max_length=255, unique=True)  # ab/cd/<sha>.<ext>
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "fichier stocké"
        verbose_name_plural = "fichiers stockés"

    def __str__(self) -> str:
        return f"{self.sha256[:12]} ({self.mime})"

    @property
    def is_image(self) -> bool:
        return self.mime.startswith("image/")

    @property
    def extension(self) -> str:
        return self.storage_key.rsplit(".", 1)[-1]


class FileUpload(models.Model):
    """Un envoi par un utilisateur : garde le nom d'origine et ouvre un court accès à son auteur."""

    stored_file = models.ForeignKey(StoredFile, on_delete=models.CASCADE, related_name="uploads")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="file_uploads")
    original_name = models.CharField("nom d'origine", max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "envoi de fichier"
        verbose_name_plural = "envois de fichiers"

    def __str__(self) -> str:
        return self.original_name or self.stored_file_id


class Thumbnail(models.Model):
    stored_file = models.ForeignKey(StoredFile, on_delete=models.CASCADE, related_name="thumbnails")
    size = models.PositiveSmallIntegerField()  # plus grand côté, en pixels
    storage_key = models.CharField(max_length=255, unique=True)

    class Meta:
        verbose_name = "vignette"
        constraints = [models.UniqueConstraint(fields=["stored_file", "size"], name="traces_thumbnail_unique_size")]

    def __str__(self) -> str:
        return f"{self.stored_file_id[:12]} · {self.size}px"


CONTEXT_QUESTIONS = ("who", "when", "what", "where")


class TraceQuerySet(models.QuerySet["Trace"]):
    def alive(self) -> TraceQuerySet:
        return self.filter(deleted_at__isnull=True)


class Trace(models.Model):
    """Ce qui reste d'une situation : photo, document, lien ou texte, déposé par l'étudiant."""

    class Kind(models.TextChoices):
        PHOTO = "photo", "Photo"
        DOCUMENT = "document", "Document"
        LINK = "link", "Lien"
        TEXT = "text", "Texte"

    class ContextStatus(models.TextChoices):
        TO_CONTEXTUALIZE = "to_contextualize", "À contextualiser"
        DONE = "done", "Contextualisée"

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="traces", verbose_name="étudiant"
    )
    situation = models.ForeignKey("situations.Situation", on_delete=models.PROTECT, related_name="traces")
    # Ce que la trace montre, indiqué par l'étudiant dès le dépôt (repris quand elle devient une preuve).
    outcomes = models.ManyToManyField(
        "referentials.LearningOutcome", blank=True, related_name="traces", verbose_name="AC"
    )
    components = models.ManyToManyField(
        "referentials.EssentialComponent", blank=True, related_name="traces", verbose_name="CE"
    )
    professional_situations = models.ManyToManyField(
        "referentials.ProfessionalSituation",
        blank=True,
        related_name="traces",
        verbose_name="situations professionnelles",
    )
    kind = models.CharField("type", max_length=10, choices=Kind.choices, default=Kind.TEXT)
    title = models.CharField("titre", max_length=200)
    body = models.TextField("texte", blank=True)
    url = models.URLField("lien", max_length=500, blank=True)
    captured_at = models.DateTimeField("déposée le", default=timezone.now)
    # Contextualisation : qui (ma part), quand, quoi, où. Remplacée par le moteur de guides en J3.
    context = models.JSONField("contextualisation", default=dict, blank=True)
    context_status = models.CharField(
        "contextualisation", max_length=20, choices=ContextStatus.choices, default=ContextStatus.TO_CONTEXTUALIZE
    )
    # Identifiant fourni par le client : un même envoi répété ne crée pas de doublon.
    client_uuid = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField("supprimée le", null=True, blank=True)

    objects = TraceQuerySet.as_manager()

    class Meta:
        verbose_name = "trace"
        ordering = ["-captured_at"]
        constraints = [models.UniqueConstraint(fields=["owner", "client_uuid"], name="traces_trace_client_uuid_unique")]
        indexes = [models.Index(fields=["owner", "deleted_at"]), models.Index(fields=["situation", "deleted_at"])]

    def __str__(self) -> str:
        return self.title

    def refresh_derived(self) -> None:
        """Type et statut de contextualisation, déduits du contenu."""
        mimes = [f.stored_file.mime for f in self.files.select_related("stored_file")]
        if mimes:
            self.kind = self.Kind.PHOTO if all(m.startswith("image/") for m in mimes) else self.Kind.DOCUMENT
        else:
            self.kind = self.Kind.LINK if self.url else self.Kind.TEXT
        filled = all(str(self.context.get(q, "")).strip() for q in CONTEXT_QUESTIONS)
        self.context_status = self.ContextStatus.DONE if filled else self.ContextStatus.TO_CONTEXTUALIZE


class TraceFile(models.Model):
    trace = models.ForeignKey(Trace, on_delete=models.CASCADE, related_name="files")
    stored_file = models.ForeignKey(StoredFile, on_delete=models.PROTECT, related_name="trace_files")
    order = models.PositiveSmallIntegerField(default=0)
    caption = models.CharField("légende", max_length=255, blank=True)

    class Meta:
        verbose_name = "fichier de trace"
        verbose_name_plural = "fichiers de traces"
        ordering = ["order", "pk"]

    def __str__(self) -> str:
        return self.caption or self.stored_file_id
