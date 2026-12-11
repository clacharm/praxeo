from django.apps import AppConfig


class IntegrationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.integrations"
    label = "integrations"
    verbose_name = "Connecteurs (ScoDoc)"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope

        from . import rules  # noqa: F401  (enregistre les règles)
        from .models import Connector, SyncRun
        from .scopes import scope_connectors, scope_sync_runs

        register_scope(Connector, scope_connectors)
        register_scope(SyncRun, scope_sync_runs)
