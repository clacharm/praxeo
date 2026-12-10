"""Lecture des fichiers protégés : droits vérifiés ici, envoi par Nginx en production."""

from __future__ import annotations

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBase
from django.utils.http import content_disposition_header
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.traces.access import can_read_file
from apps.traces.models import StoredFile
from apps.traces.services.images import ImageRejected
from apps.traces.services.storage import protected_storage
from apps.traces.tasks import THUMBNAIL_SIZES, ensure_thumbnail


def readable_file(request: Request, sha: str) -> StoredFile:
    """Le fichier, ou 404 s'il n'existe pas ou n'est pas lisible : on ne distingue pas les deux cas."""
    stored = StoredFile.objects.filter(pk=sha).first()
    if stored is None or not can_read_file(request.user, stored):
        raise Http404
    return stored


def protected_response(storage_key: str, mime: str, filename: str) -> HttpResponseBase:
    response: HttpResponseBase
    if settings.PRAXEO_SERVE_PROTECTED_DIRECTLY:
        response = FileResponse(protected_storage().open(storage_key, "rb"), content_type=mime)
    else:
        response = HttpResponse(content_type=mime)
        response["X-Accel-Redirect"] = f"{settings.PROTECTED_MEDIA_URL}{storage_key}"
    # Images affichées dans la page ; tout le reste (PDF, texte) en téléchargement.
    response["Content-Disposition"] = str(content_disposition_header(not mime.startswith("image/"), filename))
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, max-age=3600"
    return response


class FileView(APIView):
    """Contenu d'un fichier stocké."""

    @extend_schema(responses={(200, "*/*"): OpenApiTypes.BINARY})
    def get(self, request: Request, sha: str) -> HttpResponseBase:
        stored = readable_file(request, sha)
        # Nom neutre : le nom d'origine d'un autre utilisateur n'est jamais révélé.
        return protected_response(stored.storage_key, stored.mime, f"fichier-{sha[:12]}.{stored.extension}")


class ThumbnailView(APIView):
    """Vignette d'une image (320 ou 1024 px), produite à la demande si besoin."""

    @extend_schema(responses={(200, "image/*"): OpenApiTypes.BINARY})
    def get(self, request: Request, sha: str, size: int) -> HttpResponseBase:
        stored = readable_file(request, sha)
        if size not in THUMBNAIL_SIZES or not stored.is_image:
            raise Http404
        try:
            thumb = ensure_thumbnail(stored, size)
        except ImageRejected as exc:
            raise Http404 from exc
        mime = "image/png" if thumb.storage_key.endswith(".png") else "image/jpeg"
        ext = thumb.storage_key.rsplit(".", 1)[-1]
        return protected_response(thumb.storage_key, mime, f"vignette-{sha[:12]}-{size}.{ext}")
