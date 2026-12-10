from django.apps import AppConfig


class PaeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.pae"
    label = "pae"
    verbose_name = "PAÉ et preuves"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope
        from apps.traces.access import register_file_referent

        from . import rules  # noqa: F401  (enregistre les règles)
        from .models import Portfolio, Proof
        from .scopes import proof_file_referent, scope_portfolios, scope_proofs

        register_scope(Portfolio, scope_portfolios)
        register_scope(Proof, scope_proofs)
        register_file_referent(proof_file_referent)
