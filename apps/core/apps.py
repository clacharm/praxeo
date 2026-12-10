"""Configuration de l'application ``core``."""

from __future__ import annotations

from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Application socle : utilisateurs, départements, utilitaires communs."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    label = "core"
    verbose_name = "Socle"

    def ready(self) -> None:
        from apps.core import schema  # noqa: F401  (enregistre les extensions OpenAPI)
