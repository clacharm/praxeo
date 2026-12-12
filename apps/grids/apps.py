from django.apps import AppConfig


class GridsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.grids"
    label = "grids"
    verbose_name = "Grilles d'évaluation"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope

        from . import rules  # noqa: F401  (règles d'écriture)
        from .models import Grid, GridVersion
        from .scopes import scope_grids, scope_versions

        register_scope(Grid, scope_grids)
        register_scope(GridVersion, scope_versions)
