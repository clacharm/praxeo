from django.apps import AppConfig


class TestappConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "tests.authz.testapp"
    label = "testapp"

    def ready(self) -> None:
        from django.db.models import Q

        from apps.authz.models import RoleAssignment
        from apps.authz.scoping import register_scope

        from .models import ScopedThing

        def scope(user, qs):
            departments = RoleAssignment.objects.active().filter(user=user).values("department")
            return qs.filter(Q(department__in=departments) | Q(owner=user))

        register_scope(ScopedThing, scope)
