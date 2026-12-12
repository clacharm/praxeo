from django.apps import AppConfig


class FinalsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.finals"
    label = "finals"
    verbose_name = "PAÉ finaux"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope

        from . import rules  # noqa: F401  (règles d'écriture)
        from .models import FinalPortfolio, FinalRequest
        from .scopes import scope_finals, scope_requests

        register_scope(FinalRequest, scope_requests)
        register_scope(FinalPortfolio, scope_finals)
