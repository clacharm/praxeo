from django.apps import AppConfig


class TracesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.traces"
    label = "traces"
    verbose_name = "Traces et fichiers"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope

        from .access import register_file_referent
        from .models import Trace
        from .scopes import scope_traces, trace_file_referent

        register_scope(Trace, scope_traces)
        register_file_referent(trace_file_referent)
