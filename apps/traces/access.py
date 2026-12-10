"""Qui peut lire un fichier ? Les applications qui référencent des fichiers le déclarent."""

from __future__ import annotations

import datetime
from collections.abc import Callable
from typing import Any

from django.utils import timezone

from apps.traces.models import FileUpload, StoredFile

FileReferent = Callable[[Any, StoredFile], bool]

# Fenêtre pendant laquelle l'auteur d'un envoi peut relire son fichier, avant qu'il soit rattaché à une trace.
UPLOAD_GRACE = datetime.timedelta(minutes=10)

_referents: list[FileReferent] = []


def register_file_referent(fn: FileReferent) -> FileReferent:
    """Déclare une source de droits de lecture (en J2 : les traces ; en J4 : les instantanés)."""
    _referents.append(fn)
    return fn


def can_read_file(user: Any, stored: StoredFile) -> bool:
    if not getattr(user, "is_authenticated", False) or not user.is_active:
        return False
    recent = timezone.now() - UPLOAD_GRACE
    if FileUpload.objects.filter(stored_file=stored, user=user, created_at__gte=recent).exists():
        return True
    return any(fn(user, stored) for fn in _referents)
