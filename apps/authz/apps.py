from django.apps import AppConfig


class AuthzConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.authz"
    label = "authz"
    verbose_name = "Authentification et droits"

    def ready(self) -> None:
        from . import checks  # noqa: F401  (enregistre les vérifications)
