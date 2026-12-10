"""Tâches de fond des fichiers (exécutées par ``manage.py db_worker``)."""

from __future__ import annotations

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.tasks import task

from apps.traces.models import StoredFile, Thumbnail
from apps.traces.services.images import encode, open_image
from apps.traces.services.storage import protected_storage

THUMBNAIL_SIZES = (320, 1024)


def ensure_thumbnail(stored: StoredFile, size: int) -> Thumbnail:
    """Vignette d'une image à une taille donnée ; idempotent."""
    existing = Thumbnail.objects.filter(stored_file=stored, size=size).first()
    if existing is not None:
        return existing
    storage = protected_storage()
    with storage.open(stored.storage_key, "rb") as fh:
        image = open_image(fh.read())
    image.thumbnail((size, size))
    fmt = "PNG" if stored.mime == "image/png" else "JPEG"
    key = f"thumbs/{size}/{stored.sha256[:2]}/{stored.sha256}.{'png' if fmt == 'PNG' else 'jpg'}"
    if not storage.exists(key):
        storage.save(key, ContentFile(encode(image, fmt)))
    try:
        with transaction.atomic():
            return Thumbnail.objects.create(stored_file=stored, size=size, storage_key=key)
    except IntegrityError:  # créée entre-temps par une autre exécution
        return Thumbnail.objects.get(stored_file=stored, size=size)


@task()
def make_thumbnails(sha256: str) -> None:
    stored = StoredFile.objects.filter(pk=sha256).first()
    if stored is None or not stored.is_image:
        return
    for size in THUMBNAIL_SIZES:
        ensure_thumbnail(stored, size)
