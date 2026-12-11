"""Conversion HTML → PDF par Gotenberg (Chromium sans interface, en conteneur).

Le HTML est envoyé tel quel avec ses images, sans aucune URL à charger : Gotenberg n'a besoin
d'accéder ni au site ni au réseau (cf. décision ``2026-12-11-export-pdf-par-gotenberg``).
"""

from __future__ import annotations

from collections.abc import Iterable

import httpx
from django.conf import settings

TIMEOUT = httpx.Timeout(60.0, connect=5.0)
# A4, marges en centimètres ; le pied de page porte la pagination.
PAGE = {
    "paperWidth": "21cm",
    "paperHeight": "29.7cm",
    "marginTop": "1.5cm",
    "marginBottom": "1.5cm",
    "marginLeft": "1.5cm",
    "marginRight": "1.5cm",
    "printBackground": "true",
}
FOOTER = """<!DOCTYPE html>
<html><head><style>
  html, body { margin: 0; padding: 0; width: 100%; }
  div { width: 100%; text-align: center; font-family: sans-serif; font-size: 9px; color: #64748b; }
</style></head>
<body><div><span class="pageNumber"></span> / <span class="totalPages"></span></div></body></html>"""


class PdfUnavailable(RuntimeError):
    """Export PDF impossible ; le message est destiné à l'utilisateur."""


Asset = tuple[str, bytes, str]  # nom, contenu, type MIME


def html_to_pdf(html: str, assets: Iterable[Asset] = ()) -> bytes:
    base = settings.GOTENBERG_URL
    if not base:
        raise PdfUnavailable("L'export PDF n'est pas activé sur ce serveur.")
    files = [
        ("files", ("index.html", html.encode(), "text/html")),
        ("files", ("footer.html", FOOTER.encode(), "text/html")),
        *[("files", asset) for asset in assets],
    ]
    try:
        response = httpx.post(
            f"{base.rstrip('/')}/forms/chromium/convert/html", data=PAGE, files=files, timeout=TIMEOUT
        )
    except httpx.HTTPError as error:
        raise PdfUnavailable("Le service PDF ne répond pas. Réessayez plus tard.") from error
    if response.status_code != 200 or not response.content.startswith(b"%PDF"):
        raise PdfUnavailable("Le service PDF n'a pas pu produire le document.")
    return response.content
