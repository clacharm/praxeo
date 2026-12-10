from django.apps import AppConfig


class OrganizationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.organization"
    label = "organization"
    verbose_name = "Organisation pédagogique"

    def ready(self) -> None:
        from apps.authz.scoping import register_scope

        from .models import Enrollment, Group, Semester
        from .scopes import scope_enrollments, scope_groups, scope_semesters

        register_scope(Semester, scope_semesters)
        register_scope(Group, scope_groups)
        register_scope(Enrollment, scope_enrollments)
