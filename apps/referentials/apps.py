from django.apps import AppConfig


class ReferentialsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.referentials"
    label = "referentials"
    verbose_name = "Référentiels de compétences"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope

        from .models import Programme

        # Donnée de référence nationale : lisible par tout utilisateur connecté.
        register_scope(Programme, lambda user, qs: qs)
