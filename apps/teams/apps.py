from django.apps import AppConfig


class TeamsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.teams"
    label = "teams"
    verbose_name = "Équipes projet"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope

        from . import rules  # noqa: F401  (règles d'écriture)
        from .models import Team
        from .scopes import scope_teams

        register_scope(Team, scope_teams)
