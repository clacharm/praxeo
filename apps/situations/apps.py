from django.apps import AppConfig


class SituationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.situations"
    label = "situations"
    verbose_name = "Situations"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope

        from .models import Situation
        from .scopes import scope_situations

        register_scope(Situation, scope_situations)
