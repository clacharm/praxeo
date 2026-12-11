from django.apps import AppConfig


class LogbookConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.logbook"
    label = "logbook"
    verbose_name = "Carnet de suivi"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope

        from .models import Task
        from .scopes import scope_tasks

        register_scope(Task, scope_tasks)
