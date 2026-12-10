"""Fichiers stockés une seule fois, sous leur empreinte SHA-256."""

from __future__ import annotations

from django.conf import settings
from django.db import models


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
